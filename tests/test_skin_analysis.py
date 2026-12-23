"""Customer skin (acne) analysis: consent, AI proxy (mocked), private storage, ownership, deletion."""
import io
import json
import os

import pytest
from flask_jwt_extended import create_access_token
from PIL import Image
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import KhachHang
from app.services import skin_analysis_service as skin
from app.skin_models import SkinAnalysis

API = '/api/me/skin-analyses'


def photo(size=(60, 40), orientation=None):
    img = Image.new('RGB', size, (200, 160, 140))
    out = io.BytesIO()
    if orientation:
        exif = Image.Exif()
        exif[0x0112] = orientation
        img.save(out, 'JPEG', exif=exif)
    else:
        img.save(out, 'JPEG')
    out.seek(0)
    return out


def ai_result(status='ok'):
    base = dict(analysis_status=status, image_size=[60, 40], disclaimer='Chỉ tham khảo.')
    if status == 'retake_photo':
        return dict(base, lesion_count=None, predictions=[],
                    input_check=dict(passed=False, reasons=[dict(code='blurry', message='Ảnh bị mờ.')]))
    preds = [dict(bbox=[10, 10, 14, 14], type_status='confident', top3=[dict(type='papule', probability=0.95)]),
             dict(bbox=[30, 20, 33, 23], type_status='uncertain',
                  top3=[dict(type='pustule', probability=0.6), dict(type='papule', probability=0.3)])]
    return dict(base, lesion_count=2, predictions=preds,
                message={'location_only': 'Chỉ hiển thị vị trí.', 'demo': 'Chế độ thử nghiệm.'}.get(status))


@pytest.fixture()
def enabled(app):
    app.config['SKIN_ANALYSIS_ENABLED'] = True
    return app


@pytest.fixture()
def fake_ai(monkeypatch):
    calls = []

    def fake(jpeg, result=None):
        calls.append(jpeg)
        return fake.result
    fake.result = ai_result()
    monkeypatch.setattr(skin, 'call_ai', fake)
    fake.calls = calls
    return fake


def post(client, headers, consent=skin.CONSENT_VERSION, image=None):
    data = {'image': (image or photo(), 'face.jpg')}
    if consent:
        data['consent'] = consent
    return client.post(API, data=data, headers=headers, content_type='multipart/form-data')


def test_disabled_by_default(app, client, customer_auth_headers):
    app.config['SKIN_ANALYSIS_ENABLED'] = False  # a local .env may turn it on
    assert client.get('/skin-analysis').status_code == 404
    assert client.get('/skin-analysis/1').status_code == 404
    assert client.get(API, headers=customer_auth_headers).status_code == 404


def test_page_renders(enabled, client):
    r = client.get('/skin-analysis')
    assert r.status_code == 200
    assert skin.CONSENT_VERSION.encode() in r.data
    assert r.headers['Cache-Control'] == 'private, no-store'


def test_skin_pages_load_shared_customer_assets(enabled, client, monkeypatch):
    from app.routes import customer_bp as module
    # Independent of whether this checkout has generated Vite artifacts.
    monkeypatch.setattr(module, 'customer_public_assets', lambda: {'styles': ['customer-test.css'], 'entry': 'customer-test.js'})
    for path in ('/skin-analysis', '/skin-analysis/123'):
        response = client.get(path)
        assert b'customer-ui is-subpage' in response.data
        assert b'/static/portal/customer-test.css' in response.data
        assert b'/static/portal/customer-test.js' in response.data


def test_three_angles_share_batch_and_keep_labels(enabled, client, customer_auth_headers, fake_ai):
    angles = ['Chính diện', 'Nghiêng trái', 'Nghiêng phải']
    for angle in angles:
        response = client.post(API, headers=customer_auth_headers, data={
            'image': (photo(), 'capture.jpg'), 'consent': skin.CONSENT_VERSION,
            'angle': angle, 'batch_id': 'camera-test-batch',
        }, content_type='multipart/form-data')
        assert response.status_code == 200
        result = response.get_json()['data']
        assert result['angle'] == angle
        assert result['batch_id'] == 'camera-test-batch'
    result = client.get(API, headers=customer_auth_headers).get_json()['data']
    assert {row['angle'] for row in result} == set(angles)


def test_detail_page_is_private_shell_and_not_embedded_customer_data(enabled, client):
    r = client.get('/skin-analysis/123')
    assert r.status_code == 200
    assert r.headers['Cache-Control'] == 'private, no-store'
    assert b'data-analysis-id="123"' in r.data
    assert b'/skin-analysis?analysis=123' in r.data
    assert b'/api/me/skin-analyses/123/image' not in r.data
    # Private data and photos still require the existing owner-authorized APIs.
    assert client.get(f'{API}/123').status_code == 401
    assert client.get(f'{API}/123/image').status_code == 401


def test_requires_login_and_customer(enabled, client, staff_auth_headers):
    assert post(client, {}).status_code == 401
    assert post(client, staff_auth_headers).status_code == 403


def test_consent_required(enabled, client, customer_auth_headers, fake_ai):
    r = post(client, customer_auth_headers, consent=None)
    assert r.status_code == 400
    assert post(client, customer_auth_headers, consent='old-version').status_code == 400
    assert fake_ai.calls == []


def test_retake_is_returned_not_stored(enabled, client, customer_auth_headers, fake_ai):
    fake_ai.result = ai_result('retake_photo')
    r = post(client, customer_auth_headers)
    body = r.get_json()['data']
    assert r.status_code == 200 and body['saved'] is False and body['status'] == 'retake_photo'
    assert body['reasons'] == ['Ảnh bị mờ.']
    with enabled.app_context():
        assert SkinAnalysis.query.count() == 0


def test_ok_is_stored_listed_served_and_deleted(enabled, client, customer_auth_headers, fake_ai):
    r = post(client, customer_auth_headers)
    data = r.get_json()['data']
    assert r.status_code == 200 and data['saved'] is True and data['status'] == 'ok'
    assert data['lesion_count'] == 2 and data['type_counts'] == {'papule': 1}
    assert [l['type'] for l in data['lesions']] == ['papule', None]
    assert data['lesions'][1]['label'] == 'Chưa xác định loại'

    listed = client.get(API, headers=customer_auth_headers).get_json()['data']
    assert [a['id'] for a in listed] == [data['id']]
    detail = client.get(f"{API}/{data['id']}", headers=customer_auth_headers).get_json()['data']
    assert detail['image_url'] == f"{API}/{data['id']}/image"

    img = client.get(detail['image_url'], headers=customer_auth_headers)
    assert img.status_code == 200 and img.mimetype == 'image/jpeg'
    assert img.data == fake_ai.calls[0]  # stored bytes are exactly what the AI analysed
    assert img.headers['Cache-Control'] == 'private, no-store'

    with enabled.app_context():
        row = db.session.get(SkinAnalysis, data['id'])
        path = os.path.join(enabled.config['UPLOAD_FOLDER'], 'skin', str(row.makh), row.image_file)
        assert row.consent_version == skin.CONSENT_VERSION and os.path.isfile(path)
    assert client.delete(f"{API}/{data['id']}", headers=customer_auth_headers).status_code == 200
    assert not os.path.exists(path)
    assert client.get(f"{API}/{data['id']}", headers=customer_auth_headers).status_code == 404


def test_location_only_hides_types(enabled, client, customer_auth_headers, fake_ai):
    fake_ai.result = ai_result('location_only')
    data = post(client, customer_auth_headers).get_json()['data']
    assert data['status'] == 'location_only' and data['type_counts'] == {}
    assert all(l['type'] is None for l in data['lesions'])
    assert data['message'] == 'Chỉ hiển thị vị trí.'
    assert all(l['guess_type'] is None for l in data['lesions'])


def test_uncertain_legacy_guesses_survive_create_and_read_without_becoming_confirmed(enabled, client, customer_auth_headers, fake_ai):
    data = post(client, customer_auth_headers).get_json()['data']
    item = data['lesions'][1]
    assert item['type'] is None and item['probability'] is None and item['reliable'] is False
    assert item['guess_type'] == 'pustule' and item['guess_probability'] == 0.6
    assert data['type_counts'] == {'papule': 1} and data['reliable_count'] == 1
    detail = client.get(f"{API}/{data['id']}", headers=customer_auth_headers).get_json()['data']
    assert detail['lesions'][1]['guess_type'] == 'pustule'
    assert detail['lesions'][1]['reliable'] is False


def test_demo_shows_every_type_and_flags_low_confidence(enabled, client, customer_auth_headers, fake_ai):
    fake_ai.result = ai_result('demo')
    data = post(client, customer_auth_headers).get_json()['data']
    assert data['saved'] is True and data['status'] == 'demo' and data['message'] == 'Chế độ thử nghiệm.'
    assert [l['type'] for l in data['lesions']] == ['papule', 'pustule']
    assert [l['low_confidence'] for l in data['lesions']] == [False, True]
    assert data['lesions'][1]['alternatives'] == [dict(type='papule', label='Sẩn viêm', probability=0.3)]
    assert data['type_counts'] == {'papule': 1, 'pustule': 1}
    with enabled.app_context():
        assert db.session.get(SkinAnalysis, data['id']).confident_count == 1
    assert client.get(API, headers=customer_auth_headers).get_json()['data'][0]['status'] == 'demo'


def tiered_result(warnings=()):
    """BinSpa_AI tiered engine output: tier A type, tier B group, tier C location only; never blocks."""
    preds = [dict(bbox=[10, 10, 14, 14], tier='A', type='papule', group='inflammatory', probability=0.93),
             dict(bbox=[30, 20, 33, 23], tier='B', group='non_inflammatory', probability=0.88),
             dict(bbox=[40, 5, 43, 8], tier='C', lesion_probability=0.6),
             dict(bbox=[50, 5, 53, 8], tier='C', lesion_probability=0.7, guess_type='pustule', guess_probability=0.45)]
    return dict(engine='tiered', analysis_status='ok', image_size=[60, 40], disclaimer='Chỉ tham khảo.',
                warnings=[dict(code=c, message=m) for c, m in warnings], lesion_count=3, predictions=preds,
                statement='Trên dữ liệu kiểm tra có nhãn, loại mụn được hiển thị đúng khoảng 92%.')


def test_tiered_result_is_stored_with_tiers_warnings_and_statement(enabled, client, customer_auth_headers, fake_ai):
    fake_ai.result = tiered_result([('no_face', 'Không thấy rõ khuôn mặt.')])
    data = post(client, customer_auth_headers).get_json()['data']
    assert data['saved'] is True and data['status'] == 'ok' and data['engine'] == 'tiered'
    assert [(l['tier'], l['type'], l['group'], l['label']) for l in data['lesions']] == [
        ('A', 'papule', 'inflammatory', 'Sẩn viêm'), ('B', None, 'non_inflammatory', 'Mụn không viêm'),
        ('C', None, None, skin.LOCATION_LABEL), ('C', None, None, 'AI đoán: Mụn mủ')]
    assert [l['probability'] for l in data['lesions']] == [0.93, 0.88, None, 0.45]
    assert [l['reliable'] for l in data['lesions']] == [True, False, False, False]
    assert [l['low_confidence'] for l in data['lesions']] == [False, False, False, True]
    assert data['lesions'][3]['guess_type'] == 'pustule' and data['guess_counts'] == {'pustule': 1}
    assert data['type_counts'] == {'papule': 1} and data['group_counts'] == {'non_inflammatory': 1}  # guesses are not types
    assert data['location_only_count'] == 2 and data['reasons'] == ['Không thấy rõ khuôn mặt.']
    assert data['statement'].startswith('Trên dữ liệu kiểm tra') and data['highlights'][0]['type'] == 'papule'
    with enabled.app_context():
        assert db.session.get(SkinAnalysis, data['id']).confident_count == 1
    detail = client.get(f"{API}/{data['id']}", headers=customer_auth_headers).get_json()['data']
    assert detail['lesions'] == data['lesions'] and detail['statement'] == data['statement']


def test_tiered_invalid_data_is_location_only():
    result = dict(engine='tiered', analysis_status='ok', predictions=[
        dict(bbox=[1, 1, 3, 3], tier='A', type='alien', group='inflammatory', probability=0.9),   # unknown type
        dict(bbox=[1, 1, 3, 3], tier='A', type='papule', group='inflammatory', probability=1.5),  # bad probability
        dict(bbox=[1, 1, 3, 3], tier='B', group='other', probability=0.9),                      # unknown group
        dict(bbox=[1, 1, 3, 3], tier='Z', type='papule', group='inflammatory', probability=0.9),  # unknown tier
        'garbage',
        dict(bbox=[1, 1, 3, 3], tier='C', guess_type='alien', guess_probability=0.5),             # unknown guess
        dict(bbox=[1, 1, 3, 3], tier='C', guess_type='papule', guess_probability=2),              # bad guess prob
        dict(bbox=[1, 1, 3, 3], tier='B', group='inflammatory', probability=0.9, guess_type='papule', guess_probability=0.4)])
    data = skin.public_result(result)
    assert [l['tier'] for l in data['lesions']] == ['B', 'C', 'C', 'C', 'C', 'C', 'C', 'B']  # a bad type keeps a valid group
    assert [l['guess_type'] for l in data['lesions'][5:]] == [None, None, 'papule']
    assert data['lesions'][7]['label'] == 'Mụn viêm · AI đoán: Sẩn viêm' and data['lesions'][7]['probability'] == 0.9
    assert data['reliable_count'] == 0 and data['highlights'] == [] and data['type_counts'] == {}
    assert skin.public_result(dict(result, statement=5))['statement'] is None


def test_legacy_results_still_read():
    data = skin.public_result(ai_result('ok'))
    assert data['engine'] == 'legacy' and data['statement'] is None and data['group_counts'] == {}


def test_other_customer_cannot_read_or_delete(enabled, client, customer_auth_headers, fake_ai):
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    with enabled.app_context():
        other = KhachHang(hoten='Khách khác', sdt='0900000099', email='other@example.com', taikhoan='other_skin',
                          matkhau=generate_password_hash('password'), trangthai='active')
        db.session.add(other)
        db.session.commit()
        headers = {'Authorization': f"Bearer {create_access_token(identity=f'customer:{other.makh}')}"}
    for method, url in (('get', f'{API}/{analysis_id}'), ('get', f'{API}/{analysis_id}/image'),
                        ('delete', f'{API}/{analysis_id}')):
        assert getattr(client, method)(url, headers=headers).status_code == 404
    assert client.get(API, headers=headers).get_json()['data'] == []


def test_exif_orientation_applied_before_analysis(enabled, client, customer_auth_headers, fake_ai):
    post(client, customer_auth_headers, image=photo((60, 40), orientation=6))  # 6 = rotate 90° on display
    assert Image.open(io.BytesIO(fake_ai.calls[0])).size == (40, 60)


def test_rejects_non_images(enabled, client, customer_auth_headers, fake_ai):
    r = post(client, customer_auth_headers, image=io.BytesIO(b'not an image'))
    assert r.status_code == 400 and fake_ai.calls == []


def test_ai_unreachable_gives_503(enabled, client, customer_auth_headers, monkeypatch):
    import requests

    def down(*a, **k):
        raise requests.ConnectionError('refused')
    monkeypatch.setattr(skin.requests, 'post', down)
    r = post(client, customer_auth_headers)
    assert r.status_code == 503 and 'tạm ngừng' in r.get_json()['message']
    with enabled.app_context():
        assert SkinAnalysis.query.count() == 0


# ---------------------------------------------------------------------------
# Result DTO: stable ids, validation, highlights
# ---------------------------------------------------------------------------

def pred(t, p, status='confident', bbox=(10, 10, 14, 14), alt=None):
    top3 = [dict(type=t, probability=p)] + ([alt] if alt else [])
    return dict(bbox=list(bbox), type_status=status, top3=top3)


def test_lesion_ids_and_invalid_data_never_promoted():
    result = dict(analysis_status='ok', predictions=[
        pred('papule', 0.9),
        pred('papule', float('nan')),
        pred('papule', 1.5),
        pred('alien', 0.9),                                       # unknown label
        pred('pustule', 0.8, bbox=(20, 20, 10, 10)),              # inverted box
        dict(bbox=[1, 1, 3, 3], top3=[dict(type='nodule', probability=0.99)]),  # no type_status
        pred('papule', 0.9, alt=dict(type='pustule', probability='x')),
        'garbage',
        dict(bbox=[1, 1, 3, 3], type_status='confident',
             top3=[dict(type='bad', probability=0.9), dict(type='nodule', probability=0.8)]),
    ])
    data = skin.public_result(result)
    items = data['lesions']
    assert [x['id'] for x in items] == list(range(1, 10)) and data['lesion_count'] == 9
    assert [x['type'] for x in items] == ['papule', None, None, None, 'pustule', None, 'papule', None, None]
    assert items[4]['bbox'] is None and items[7]['bbox'] is None and items[0]['bbox'] == [10, 10, 14, 14]
    assert items[6]['alternatives'] == []                          # invalid alternative dropped
    assert items[8]['probability'] is None                         # invalid top-1 is not replaced by top-2
    assert data['reliable_count'] == 3 and data['highlights'] == [
        dict(type='papule', label='Sẩn viêm', count=2, max_probability=0.9),
        dict(type='pustule', label='Mụn mủ', count=1, max_probability=0.8)]


def test_highlights_top3_order_and_ties():
    result = dict(analysis_status='ok', predictions=[
        pred('open_comedo', 0.7), pred('papule', 0.8), pred('pustule', 0.8), pred('pustule', 0.6),
        pred('nodule', 0.99, status='uncertain'), pred('closed_comedo', 0.8)])
    highlights = skin.public_result(result)['highlights']
    # equal max -> more lesions first -> type code; uncertain nodule never highlighted; at most 3 types
    assert [h['type'] for h in highlights] == ['pustule', 'closed_comedo', 'papule']
    for status in ('demo', 'location_only'):
        assert skin.public_result(dict(result, analysis_status=status))['highlights'] == []


def test_empty_result_has_no_highlights():
    data = skin.public_result(dict(analysis_status='ok', predictions=[]))
    assert data['lesion_count'] == 0 and data['highlights'] == [] and data['reliable_count'] == 0


# ---------------------------------------------------------------------------
# Gemini service suggestions
# ---------------------------------------------------------------------------

from app.models import DichVu  # noqa: E402
from app.services import ai_service  # noqa: E402
from app.services import skin_recommendation_service as recs  # noqa: E402


def gemini_reply(obj):
    text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    return {'candidates': [{'content': {'parts': [{'text': text}]}}]}


@pytest.fixture()
def recommend(enabled, monkeypatch):
    """Recommendations on, 6 services mapped (#5 inactive, #6 only for pustule), Gemini mocked."""
    recs.reset()
    enabled.config['SKIN_RECOMMENDATIONS_ENABLED'] = True
    with enabled.app_context():
        services = [DichVu(tendv=f'Dịch vụ {i}', gia=100000 * i, thoiluong=30 + i, active=i != 5,
                           mota=f'Mô tả thật {i}') for i in range(1, 7)]
        db.session.add_all(services)
        db.session.commit()
        ids = [s.madv for s in services]
    enabled.config['SKIN_SERVICE_MAP'] = json.dumps({'papule': ids[:5], 'pustule': [ids[5]]})
    calls = []

    def fake(payload):
        calls.append(payload)
        if isinstance(fake.reply, Exception):
            raise fake.reply
        reply = json.loads(json.dumps(fake.reply))
        # Default valid evidence for fixtures that are not exercising matching itself.
        if isinstance(reply, dict) and isinstance(reply.get('recommendations'), list):
            facts = json.loads(payload['contents'][0]['parts'][0]['text'].split('DỮ LIỆU ĐẦU VÀO:\n', 1)[1])
            for item in reply['recommendations']:
                if isinstance(item, dict):
                    item.setdefault('matched_type_codes', list(facts['customer_skin_findings']['type_counts'])[:1])
        return gemini_reply(reply)
    fake.reply = dict(summary='Gợi ý theo kết quả.', recommendations=[])
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    fake.calls, fake.ids = calls, ids
    yield fake
    recs.reset()


NO_HEALTH = {'conditions': ['none']}


def suggest(client, headers, analysis_id, consent=recs.CONSENT_VERSION, health=NO_HEALTH):
    body = {'consent': consent, **({'health': health} if health is not None else {})}
    return client.post(f'{API}/{analysis_id}/recommendations', json=body, headers=headers)


def test_suggestions_need_the_health_answer_first(recommend, client, customer_auth_headers, fake_ai):
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    for health in (None, {'conditions': []}, {'conditions': ['none', 'allergy']}):
        r = suggest(client, customer_auth_headers, analysis_id, health=health)
        assert r.status_code == 400 and 'sức khỏe' in r.get_json()['message'], health
    assert recommend.calls == []


def test_declared_pregnancy_hides_risky_services_from_gemini(recommend, enabled, client, customer_auth_headers, fake_ai):
    s1, s2, s3, s4, s5, s6 = recommend.ids
    with enabled.app_context():
        db.session.get(DichVu, s2).tendv = 'Laser trị thâm mụn'
        db.session.get(DichVu, s3).mota = 'Peel da hóa học làm sạch'
        db.session.get(DichVu, s4).mota = 'Tiệm spa gần nhà, làm sạch dịu nhẹ'  # "tiệm" is not an injection
        db.session.get(DichVu, s6).health_advice = 'Không phù hợp với người đang mang thai.'
        db.session.commit()
    recommend.reply = dict(summary='Gợi ý.', recommendations=[dict(service_id=s2, reason='Laser.'),
                                                              dict(service_id=s1, reason='Chăm sóc da.')])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    data = suggest(client, customer_auth_headers, analysis_id,
                   health={'conditions': ['pregnant'], 'detail': 'Thai 4 tháng'}).get_json()['data']

    facts = json.loads(recommend.calls[0]['contents'][0]['parts'][0]['text'].split('DỮ LIỆU ĐẦU VÀO:\n', 1)[1])
    assert sorted(s['service_id'] for s in facts['available_spa_services']) == [s1, s4, s6]
    sent = json.dumps(recommend.calls[0], ensure_ascii=False)
    # Gemini reads the fixed condition label next to each service's spa-written advice; the typed detail stays private.
    assert facts['customer_declared_health'] == ['Đang mang thai']
    assert {s['service_id']: s['health_advice'] for s in facts['available_spa_services']}[s6] == 'Không phù hợp với người đang mang thai.'
    assert 'Thai 4 tháng' not in sent and 'pregnant' not in sent and 'health_advice' in recommend.calls[0]['contents'][0]['parts'][0]['text']
    assert [c['madv'] for c in data['recommendations']] == [s1]  # Gemini cannot bring a hidden service back
    assert 'Đang mang thai' in data['health_notice'] and 'nhân viên tư vấn' in data['health_notice']
    assert 'Đang mang thai' in data['booking_note'] and 'Thai 4 tháng' in data['booking_note']

    # Another answer is another result, not the cached one.
    recommend.reply = dict(summary='Gợi ý.', recommendations=[dict(service_id=s2, reason='Laser.')])
    plain = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert [c['madv'] for c in plain['recommendations']] == [s2]
    assert plain['health_notice'] is None and plain['booking_note'] == '' and len(recommend.calls) == 2
    plain_facts = json.loads(recommend.calls[1]['contents'][0]['parts'][0]['text'].split('DỮ LIỆU ĐẦU VÀO:\n', 1)[1])
    assert 'customer_declared_health' not in plain_facts
    assert all('health_advice' not in item for item in plain_facts['available_spa_services'])  # no condition: smaller prompt


def test_recommendations_disabled_by_flag(enabled, client, customer_auth_headers, fake_ai):
    enabled.config['SKIN_RECOMMENDATIONS_ENABLED'] = False
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    assert suggest(client, customer_auth_headers, analysis_id).status_code == 404


def test_recommendations_auto_suggest_without_extra_consent(recommend, client, customer_auth_headers, fake_ai):
    recommend.reply = dict(summary='Gợi ý.', recommendations=[dict(service_id=recommend.ids[0], reason='Chăm sóc da.')])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    data = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert data['status'] == 'ok' and data['analysis_id'] == analysis_id
    assert len(recommend.calls) == 1


def test_no_treatment_suggestions_without_reliable_types(recommend, client, customer_auth_headers, fake_ai):
    fake_ai.result = ai_result('location_only')
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    data = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert data['status'] == 'insufficient_evidence' and data['recommendations'] == [] and data['message']
    assert recommend.calls == []


def test_demo_suggestions_use_every_typed_lesion_and_are_flagged(recommend, client, customer_auth_headers, fake_ai):
    s1, s6 = recommend.ids[0], recommend.ids[5]
    recommend.reply = dict(summary='Gợi ý thử nghiệm.', recommendations=[
        dict(service_id=s6, reason=''),
        dict(service_id=s1, reason='Có thể tham khảo.')])
    fake_ai.result = ai_result('demo')
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    data = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert data['status'] == 'ok' and data['demo'] is True
    assert [c['madv'] for c in data['recommendations']] == [s6, s1]
    assert 'thử nghiệm' in data['recommendations'][0]['reason']
    facts = json.loads(recommend.calls[0]['contents'][0]['parts'][0]['text'].split('DỮ LIỆU ĐẦU VÀO:\n', 1)[1])
    assert facts['mode'] == 'demo'


def test_tiered_suggestions_use_only_typed_lesions(recommend, client, customer_auth_headers, fake_ai):
    recommend.reply = dict(summary='Gợi ý.', recommendations=[dict(service_id=recommend.ids[0], reason='')])
    fake_ai.result = tiered_result()
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    data = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert data['status'] == 'ok' and not data.get('demo')


def test_recommendations_are_validated_against_server_data(recommend, client, customer_auth_headers, fake_ai):
    s1, s2, s3, s4, s5, s6 = recommend.ids
    recommend.reply = dict(summary='Có thể tham khảo các dịch vụ sau.', recommendations=[
        dict(service_id=s1, reason='Có thể tham khảo cho sẩn viêm.'),
        dict(service_id=s1, reason='Trùng'),
        dict(service_id=99999, reason='Không tồn tại'),
        dict(service_id=s5, reason='Đã ngừng'),
        dict(service_id=s3, reason='Cam kết chữa khỏi 100%'),
        dict(service_id=str(s4), reason='Chỉ 99.000đ <b>hôm nay</b>'),
        dict(service_id=s2, reason='Quá giới hạn 3'),
    ])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    r = suggest(client, customer_auth_headers, analysis_id)
    data = r.get_json()['data']
    assert r.status_code == 200 and data['status'] == 'ok' and data['analysis_id'] == analysis_id
    cards = data['recommendations']
    assert [c['madv'] for c in cards] == [s1, s3, s4]
    assert cards[0]['reason'] == 'Có thể tham khảo cho sẩn viêm.'
    assert all('chữa khỏi' not in c['reason'] and '99.000' not in c['reason'] for c in cards)
    assert cards[0]['gia'] == '100000.00' and cards[0]['thoiluong'] == 31  # from the database
    assert cards[2]['booking_url'] == f'/appointments/create?service={s4}' and cards[2]['detail_url'] == f'/services/{s4}'

    # Gemini saw derived facts and real candidates only: no photo, boxes, customer data
    sent = json.dumps(recommend.calls[0], ensure_ascii=False)
    for forbidden in ('bbox', 'image', 'customer@example.com', '0900000002', 'Khách hàng Test', '/uploads', 'Bearer'):
        assert forbidden not in sent
    facts = json.loads(recommend.calls[0]['contents'][0]['parts'][0]['text'].split('DỮ LIỆU ĐẦU VÀO:\n', 1)[1])
    assert facts['customer_skin_findings']['total_focus_points'] >= 1
    assert sorted(s['service_id'] for s in facts['available_spa_services']) == [s1, s2, s3, s4, s6]

    # Cached per analysis + catalog: no second Gemini call; deleting the analysis drops the cache.
    assert suggest(client, customer_auth_headers, analysis_id).get_json()['data'] == data
    assert len(recommend.calls) == 1
    client.delete(f'{API}/{analysis_id}', headers=customer_auth_headers)
    assert not recs._cache
    assert suggest(client, customer_auth_headers, analysis_id).status_code == 404


def test_catalog_change_invalidates_cache(recommend, enabled, client, customer_auth_headers, fake_ai):
    s1 = recommend.ids[0]
    recommend.reply = dict(summary='', recommendations=[dict(service_id=s1, reason='Ok.')])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    assert suggest(client, customer_auth_headers, analysis_id).get_json()['data']['status'] == 'ok'
    with enabled.app_context():
        db.session.get(DichVu, s1).active = False
        db.session.commit()
    recommend.reply = dict(summary='', recommendations=[])
    data = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert len(recommend.calls) == 2 and data['status'] == 'no_matching_services'


def c3_condition_result(types):
    return dict(engine='c3', analysis_status='ok', image_size=[60, 40], predictions=[
        dict(type=code, score=0.8, bbox=[10, 10, 15, 15]) for code in types])


def test_scar_dominant_scan_prioritizes_scar_services_over_acne(recommend, client, customer_auth_headers, fake_ai):
    fake_ai.result = c3_condition_result(['atrophic_scar'] * 7 + ['hypertrophic_scar'] * 2 + ['closed_comedo'] * 3)
    acne1, acne2, scar1, scar2 = recommend.ids[:4]
    recommend.reply = dict(summary='Ưu tiên chăm sóc vùng sẹo.', recommendations=[
        dict(service_id=acne1, matched_type_codes=['closed_comedo'], reason='Chăm sóc vùng bít tắc.'),
        dict(service_id=acne2, matched_type_codes=['closed_comedo'], reason='Làm sạch vùng mụn.'),
        dict(service_id=scar1, matched_type_codes=['atrophic_scar'], reason='Chăm sóc vùng sẹo lõm.'),
        dict(service_id=scar2, matched_type_codes=['hypertrophic_scar'], reason='Chăm sóc vùng sẹo lồi.'),
    ])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    data = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert [s['madv'] for s in data['recommendations']] == [scar1, scar2, acne1]
    facts = json.loads(recommend.calls[0]['contents'][0]['parts'][0]['text'].split('DỮ LIỆU ĐẦU VÀO:\n', 1)[1])['customer_skin_findings']
    assert facts['condition_counts'] == {'acne': 3, 'scar': 9, 'pigmentation': 0}
    assert facts['primary_concern'] == 'Sẹo'
    assert facts['type_counts']['atrophic_scar'] == 7 and facts['type_counts']['hypertrophic_scar'] == 2


def test_few_scar_services_do_not_get_padded_with_more_acne_services(recommend, client, customer_auth_headers, fake_ai):
    fake_ai.result = c3_condition_result(['atrophic_scar'] * 8 + ['closed_comedo'] * 2)
    acne1, acne2, scar = recommend.ids[:3]
    recommend.reply = dict(summary='', recommendations=[
        dict(service_id=acne1, matched_type_codes=['closed_comedo'], reason='Làm sạch.'),
        dict(service_id=acne2, matched_type_codes=['closed_comedo'], reason='Làm sạch.'),
        dict(service_id=scar, matched_type_codes=['atrophic_scar'], reason='Chăm sóc sẹo lõm.'),
    ])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    data = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert [s['madv'] for s in data['recommendations']] == [scar, acne1]


@pytest.mark.parametrize('types, primary', [
    (['melasma'] * 5 + ['papule'], 'Nám / tăng sắc tố'),
    (['papule'] * 3 + ['closed_comedo'] * 3 + ['atrophic_scar'] * 5, 'Mụn'),
    (['hypertrophic_scar'] * 4, 'Sẹo'),
])
def test_primary_concern_uses_all_classified_groups(types, primary):
    findings = recs.summarize_skin_condition(skin.public_result(c3_condition_result(types)))
    assert findings['primary_concern'] == primary


def test_unknown_and_uncertain_points_are_not_counted_as_acne():
    findings = recs.summarize_skin_condition(dict(status='ok', lesions=[
        dict(type='atrophic_scar', reliable=True),
        dict(type=None, guess_type='closed_comedo', tier='C'),
        dict(type=None, group='non_inflammatory', tier='B'),
        dict(type='papule', reliable=False),
        dict(type=None),
    ]))
    assert findings['condition_counts'] == {'scar': 1, 'acne': 0, 'pigmentation': 0}
    assert findings['classified_points'] == 1 and findings['unclassified_points'] == 4
    assert findings['primary_concern'] == 'Sẹo'


@pytest.mark.parametrize('matched', [None, [], ['hypertrophic_scar'], ['not_a_type']])
def test_recommendation_requires_type_evidence_from_this_scan(recommend, client, customer_auth_headers, fake_ai, matched):
    fake_ai.result = c3_condition_result(['atrophic_scar'] * 3)
    recommend.reply = dict(summary='', recommendations=[
        dict(service_id=recommend.ids[0], matched_type_codes=matched, reason='Chăm sóc da.')])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    assert suggest(client, customer_auth_headers, analysis_id).status_code == 502


def test_recommendation_policy_version_invalidates_cache(recommend, client, customer_auth_headers, fake_ai, monkeypatch):
    recommend.reply = dict(summary='', recommendations=[dict(service_id=recommend.ids[0], reason='Chăm sóc da.')])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    assert suggest(client, customer_auth_headers, analysis_id).status_code == 200
    monkeypatch.setattr(recs, 'PROMPT_VERSION', recs.PROMPT_VERSION + 1)
    assert suggest(client, customer_auth_headers, analysis_id).status_code == 200
    assert len(recommend.calls) == 2


def test_gemini_empty_choice_is_no_match(recommend, client, customer_auth_headers, fake_ai):
    recommend.reply = dict(summary='', recommendations=[])
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    data = suggest(client, customer_auth_headers, analysis_id).get_json()['data']
    assert data['status'] == 'no_matching_services' and data['recommendations'] == []


@pytest.mark.parametrize('reply, status', [
    ('not json', 502),
    ({'recommendations': 'x'}, 502),
    ({'recommendations': [{'service_id': 99999, 'matched_type_codes': ['papule'], 'reason': 'x'}]}, 502),
    (ai_service.AINotConfigured('no key'), 503),
    (ai_service.AIUpstreamError('down'), 502),
])
def test_provider_failure_keeps_scan_result(recommend, client, customer_auth_headers, fake_ai, reply, status):
    recommend.reply = reply
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    r = suggest(client, customer_auth_headers, analysis_id)
    assert r.status_code == status and r.get_json()['success'] is False
    assert client.get(f'{API}/{analysis_id}', headers=customer_auth_headers).status_code == 200
    assert not recs._running and not recs._cache


def test_recommendation_budget_and_single_flight(recommend, enabled, client, customer_auth_headers, fake_ai,
                                                 monkeypatch):
    monkeypatch.setattr(recs, 'CALLS_PER_WINDOW', 1)
    recommend.reply = ai_service.AIUpstreamError('down')  # failures are not cached, so a retry calls Gemini again
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    assert suggest(client, customer_auth_headers, analysis_id).status_code == 502
    assert suggest(client, customer_auth_headers, analysis_id).status_code == 429
    recs.reset()
    recs._running.add((enabled.config['TEST_CUSTOMER_ID'], analysis_id))
    assert suggest(client, customer_auth_headers, analysis_id).status_code == 409
    assert len(recommend.calls) == 1


def test_other_customer_cannot_get_recommendations(recommend, enabled, client, customer_auth_headers, fake_ai):
    analysis_id = post(client, customer_auth_headers).get_json()['data']['id']
    with enabled.app_context():
        other = KhachHang(hoten='Khách khác', sdt='0900000098', email='other2@example.com', taikhoan='other_skin2',
                          matkhau=generate_password_hash('password'), trangthai='active')
        db.session.add(other)
        db.session.commit()
        headers = {'Authorization': f"Bearer {create_access_token(identity=f'customer:{other.makh}')}"}
    assert suggest(client, headers, analysis_id).status_code == 404
    assert suggest(client, {}, analysis_id).status_code == 401
    assert recommend.calls == []


def test_page_shows_recommendation_block_only_when_enabled(enabled, client):
    enabled.config['SKIN_RECOMMENDATIONS_ENABLED'] = False
    assert b'id="skinRecs"' not in client.get('/skin-analysis').data
    enabled.config['SKIN_RECOMMENDATIONS_ENABLED'] = True
    page = client.get('/skin-analysis').data.decode()
    assert 'id="skinRecs"' in page


def test_staff_can_view_customer_skin_history_and_image(enabled, client, customer_auth_headers, fake_ai):
    from app.models import NhanVien
    res = post(client, customer_auth_headers).get_json()
    analysis_id = res['data']['id']
    customer_id = enabled.config['TEST_CUSTOMER_ID']

    with enabled.app_context():
        staff = NhanVien.query.filter_by(role='letan').first()
        if not staff:
            staff = NhanVien(hoten='Lễ tân', sdt='0988776655', email='letan@example.com', taikhoan='letan_test',
                             matkhau=generate_password_hash('password'), role='letan', macv=1, trangthai=True)
            db.session.add(staff)
            db.session.commit()
        staff_token = create_access_token(identity=f'staff:{staff.manv}')
        staff_headers = {'Authorization': f'Bearer {staff_token}'}

    # Staff can fetch customer's skin history
    r_hist = client.get(f'/api/admin/customers/{customer_id}/skin-analyses', headers=staff_headers)
    assert r_hist.status_code == 200
    item = next(item for item in r_hist.get_json()['data'] if item['id'] == analysis_id)
    assert item['types'] == skin.type_summary(item['type_counts'])  # staff see which lesion types were found

    # Staff can fetch customer's skin photo
    r_img = client.get(f'/api/admin/customers/{customer_id}/skin-analyses/{analysis_id}/image', headers=staff_headers)
    assert r_img.status_code == 200
    assert r_img.mimetype == 'image/jpeg'


def test_type_summary_labels_and_orders_lesion_types():
    rows = skin.type_summary({'papule': 2, 'pustule': 5, 'open_comedo': 2, 'bogus': 9, 'melasma': 0, 'nodule': 'x'})
    assert [(r['label'], r['count'], r['group']) for r in rows] == [
        ('Mụn mủ', 5, 'Mụn viêm'), ('Mụn đầu đen', 2, 'Mụn không viêm'), ('Sẩn viêm', 2, 'Mụn viêm')]
    assert skin.type_summary(None) == [] and skin.type_summary({}) == []
