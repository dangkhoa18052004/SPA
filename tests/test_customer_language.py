from app.extensions import db
from app.models import DichVu, KhachHang
from app.services import customer_language as language
import json


def test_language_catalog_uses_public_fields_and_reuses_cache(app, client, monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    calls = []
    monkeypatch.setattr(language.ai_service, 'is_configured', lambda: True)
    def translate(texts):
        calls.append(texts)
        return {text: 'English translation' for text in texts}
    monkeypatch.setattr(language, 'translate_public_batch', translate)
    with app.app_context():
        service = DichVu(tendv='Dịch vụ thử mới không có trong từ điển', mota='Mô tả công khai mới', gia=123000, thoiluong=30, active=True)
        db.session.add(service)
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        private_name = customer.hoten
        db.session.commit()
        service_id = service.madv
    result = client.get('/api/customer-language/en')
    assert result.status_code == 200
    data = result.get_json()
    assert data['complete'] and data['translations']['Mô tả công khai mới'] == 'English translation'
    assert private_name not in data['translations']
    assert result.headers['Cache-Control'] == 'no-store'
    client.get('/api/customer-language/en')
    assert len(calls) == 1
    with app.app_context():
        assert db.session.get(DichVu, service_id).mota == 'Mô tả công khai mới'
    assert (tmp_path / 'customer-language-en.json').exists()


def test_language_provider_failure_is_explicit_and_retryable(app, client, monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    monkeypatch.setattr(language.ai_service, 'is_configured', lambda: True)
    with app.app_context():
        db.session.add(DichVu(tendv='Dịch vụ mới cần bản dịch chưa lưu', gia=123000, thoiluong=30, active=True))
        db.session.commit()
    def fail(_):
        raise language.ai_service.AIUpstreamError('Unavailable')
    monkeypatch.setattr(language, 'translate_public_batch', fail)
    assert client.get('/api/customer-language/en').get_json()['complete'] is False
    monkeypatch.setattr(language, 'translate_public_batch', lambda texts: {text: 'New service' for text in texts})
    assert client.get('/api/customer-language/en').get_json()['complete'] is True


def test_language_endpoint_rejects_arbitrary_private_text(client):
    assert client.post('/api/customer-language/en', json={'texts':['Private customer note']}).status_code == 405


def test_public_translation_preserves_prices_and_rejects_bad_shape(app, monkeypatch):
    import pytest
    with app.test_request_context():
        monkeypatch.setattr(language.ai_service, 'call_gemini', lambda _: {'candidates':[{'content':{'parts':[{'text':'["Package 11 sessions"]'}]}}]})
        with pytest.raises(language.ai_service.AIUpstreamError):
            language.translate_public_batch(['Gói 10 buổi'])
        monkeypatch.setattr(language.ai_service, 'call_gemini', lambda _: {'candidates':[{'content':{'parts':[{'text':'["Package 10 sessions"]'}]}}]})
        assert language.translate_public_batch(['Gói 10 buổi']) == {'Gói 10 buổi':'Package 10 sessions'}


def test_english_service_search_uses_translated_catalog_and_original_ids(app, client, monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    (tmp_path/'customer-language-en.json').write_text(json.dumps({'Dịch vụ mới kiểm tra ngôn ngữ':'Unique English facial'}),encoding='utf-8')
    with app.app_context():
        service = DichVu(tendv='Dịch vụ mới kiểm tra ngôn ngữ', gia=250000, thoiluong=30, active=True)
        db.session.add(service); db.session.commit()
        service_id = service.madv
    result = client.get('/api/services?lang=en&search=Unique%20English&per_page=1').get_json()
    assert result['total'] == 1 and result['services'][0]['madv'] == service_id
    assert result['services'][0]['tendv'] == 'Dịch vụ mới kiểm tra ngôn ngữ'
    assert client.get('/api/services?lang=en&search=Unique%20English&min_price=300000&per_page=1').get_json()['total'] == 0
