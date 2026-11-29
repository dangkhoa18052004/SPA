"""C3 (8-class) engine adapter and the per-lesion Skinive second opinion (AI service and Skinive mocked)."""
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import KhachHang
from app.services import skin_analysis_service as skin
from app.skin_models import SkinAnalysis
from test_skin_analysis import API, enabled, fake_ai, post  # noqa: F401  (fixtures)


class Reply:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body


def c3_raw():
    return dict(status='processed', research_only=True, statement='Bản nghiên cứu C3 S1T1 · SEED_SENSITIVE.', seed=2026,
                model='C3_S1T1_seed2026', model_sha256='abc', bundle_sha256='def', threshold_profile='FULL_VAL40_T1',
                image_size=[60, 40], preview='data:image/jpeg;base64,' + 'A' * 5000, warnings=['GPU nền.'],
                predictions=[dict(bbox_xyxy=[10, 10, 14, 14], class_id=2, label='papule', label_vi='Sẩn viêm', score=0.61, source='NB2'),
                             dict(bbox_xyxy=[20, 5, 40, 25], class_id=5, label='melasma', label_vi='Nám', score=0.83, source='NB2'),
                             dict(bbox_xyxy=[30, 20, 36, 26], class_id=6, label='atrophic_scar', label_vi='Sẹo lõm', score=0.7, source='NB2'),
                             dict(bbox_xyxy=[1, 1, 2, 2], class_id=9, label='unknown', score=0.9, source='NB2'),
                             dict(bbox_xyxy=[5, 5, 9, 9], class_id=4, label='nodule', score=1.7, source='B0')])


def test_c3_engine_posts_seed_drops_preview_and_shows_eight_classes(enabled, client, customer_auth_headers, monkeypatch):
    enabled.config.update(AI_SKIN_ENGINE='c3', AI_SKIN_URL='http://c3.invalid', AI_SKIN_C3_SEED=43)
    calls = []

    def fake_post(url, **kw):
        calls.append((url, kw.get('data')))
        return Reply(c3_raw())
    monkeypatch.setattr(skin.requests, 'post', fake_post)
    data = post(client, customer_auth_headers).get_json()['data']
    assert calls == [('http://c3.invalid/api/analyze', {'seed': '43'})]
    assert data['engine'] == 'c3' and data['status'] == 'ok' and data['saved'] is True
    assert [(l['type'], l['tier'], l['reliable']) for l in data['lesions']] == [
        ('papule', 'A', True), ('melasma', 'A', True), ('atrophic_scar', 'A', True), (None, 'C', False), (None, 'C', False)]
    assert [l['group'] for l in data['lesions'][:3]] == ['inflammatory', 'pigmentation', 'scar']
    assert data['lesions'][1]['label'] == 'Nám' and data['type_counts'] == {'papule': 1, 'melasma': 1, 'atrophic_scar': 1}
    assert data['statement'].startswith('Bản nghiên cứu') and data['reasons'] == ['GPU nền.']
    with enabled.app_context():
        stored = db.session.get(SkinAnalysis, data['id']).result
        assert 'preview' not in stored and stored['seed'] == 2026 and stored['engine'] == 'c3'


def test_c3_busy_and_bad_status(enabled, client, customer_auth_headers, monkeypatch):
    enabled.config.update(AI_SKIN_ENGINE='c3', AI_SKIN_URL='http://c3.invalid')
    monkeypatch.setattr(skin.requests, 'post', lambda url, **kw: Reply({'status': 'technical_error'}, 503))
    r = post(client, customer_auth_headers)
    assert r.status_code == 503 and 'bận' in r.get_json()['message']
    monkeypatch.setattr(skin.requests, 'post', lambda url, **kw: Reply({'status': 'technical_error'}))
    assert post(client, customer_auth_headers).status_code == 502
    with enabled.app_context():
        assert SkinAnalysis.query.count() == 0


def skinive_reply(outcome='predict_success'):
    return Reply(dict(outcome=outcome, region=[0, 0, 40, 40], calls_used=2, cap=20, predict=dict(
        class_raw='2A_acne_pustular', probability=97.0, recommendation='Recommended additional examination',
        top=[dict(**{'class': 'Acne Pustular'}, class_raw='2A_acne_pustular', probability=97.0, risk_level='medium'),
             dict(**{'class': 'Acne Vulgaris'}, class_raw='2A_acne_vulgaris', probability=2.7, risk_level='medium')]) if outcome == 'predict_success' else None))


def lesion_url(analysis_id, lesion_id=1):
    return f'{API}/{analysis_id}/lesions/{lesion_id}/skinive'


def test_skinive_needs_flag_consent_and_sends_the_stored_box_once(enabled, client, customer_auth_headers, fake_ai, monkeypatch):
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    consent = {'consent': skin.SKINIVE_CONSENT_VERSION}
    assert client.post(lesion_url(analysis_id), json=consent, headers=customer_auth_headers).status_code == 404  # off

    enabled.config.update(SKINIVE_URL='http://skinive.invalid')
    calls = []

    def fake_post(url, **kw):
        calls.append((url, kw['data'], kw['files']['image'][1]))
        return skinive_reply()
    monkeypatch.setattr(skin.requests, 'post', fake_post)
    detail = client.get(f'{API}/{analysis_id}', headers=customer_auth_headers).get_json()['data']
    assert detail['skinive_enabled'] is True and detail['skinive'] == {}

    r = client.post(lesion_url(analysis_id), json={'consent': 'old'}, headers=customer_auth_headers)
    assert r.status_code == 400 and calls == []
    r = client.post(lesion_url(analysis_id), json=consent, headers=customer_auth_headers)
    data = r.get_json()['data']
    assert r.status_code == 200 and data['cached'] is False and data['outcome'] == 'predict_success'
    assert [(t['code'], t['percent']) for t in data['top']] == [('2A_acne_pustular', 97.0), ('2A_acne_vulgaris', 2.7)]
    assert calls[0][0] == 'http://skinive.invalid/skinive' and calls[0][1] == {'bbox': '10,10,14,14'}
    assert calls[0][2] == fake_ai.calls[0]  # the stored photo, i.e. the bytes the boxes belong to

    again = client.post(lesion_url(analysis_id), json={}, headers=customer_auth_headers).get_json()['data']
    assert again['cached'] is True and len(calls) == 1  # saved answer: no second outside call, no consent needed
    detail = client.get(f'{API}/{analysis_id}', headers=customer_auth_headers).get_json()['data']
    assert detail['skinive']['1']['top'][0]['name'] == 'Acne Pustular'


def test_skinive_rejection_is_saved_but_budget_errors_are_not(enabled, client, customer_auth_headers, fake_ai, monkeypatch):
    enabled.config.update(SKINIVE_URL='http://skinive.invalid')
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    consent = {'consent': skin.SKINIVE_CONSENT_VERSION}
    monkeypatch.setattr(skin.requests, 'post', lambda url, **kw: Reply({'outcome': 'stopped_scan_budget_exhausted'}))
    r = client.post(lesion_url(analysis_id), json=consent, headers=customer_auth_headers)
    assert r.status_code == 503 and 'hết lượt' in r.get_json()['message']
    monkeypatch.setattr(skin.requests, 'post', lambda url, **kw: Reply({'error': 'bbox_outside_image'}, 400))
    assert client.post(lesion_url(analysis_id), json=consent, headers=customer_auth_headers).status_code == 400
    monkeypatch.setattr(skin.requests, 'post', lambda url, **kw: skinive_reply('validate_rejected_no_predict'))
    data = client.post(lesion_url(analysis_id, 2), json=consent, headers=customer_auth_headers).get_json()['data']
    assert data['outcome'] == 'validate_rejected_no_predict' and data['top'] == []
    detail = client.get(f'{API}/{analysis_id}', headers=customer_auth_headers).get_json()['data']
    assert list(detail['skinive']) == ['2']
    assert client.post(lesion_url(analysis_id, 99), json=consent, headers=customer_auth_headers).status_code == 404


def test_skinive_other_customer_and_unreachable(enabled, client, customer_auth_headers, fake_ai, monkeypatch):
    import requests
    enabled.config.update(SKINIVE_URL='http://skinive.invalid')
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    with enabled.app_context():
        other = KhachHang(hoten='Khách khác', sdt='0900000098', email='other2@example.com', taikhoan='other_skinive',
                          matkhau=generate_password_hash('password'), trangthai='active')
        db.session.add(other)
        db.session.commit()
        headers = {'Authorization': f"Bearer {create_access_token(identity=f'customer:{other.makh}')}"}
    consent = {'consent': skin.SKINIVE_CONSENT_VERSION}
    assert client.post(lesion_url(analysis_id), json=consent, headers=headers).status_code == 404

    def down(*a, **k):
        raise requests.ConnectionError('refused')
    monkeypatch.setattr(skin.requests, 'post', down)
    r = client.post(lesion_url(analysis_id), json=consent, headers=customer_auth_headers)
    assert r.status_code == 503 and 'tạm ngừng' in r.get_json()['message']
