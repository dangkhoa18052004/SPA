"""Giai đoạn 5: Gemini booking agent + business summary. Gemini luôn được mock; không gọi mạng."""
import json
from datetime import timedelta, time

import pytest
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models import AIBookingDraft, LichHen, KhachHang, DichVu, CaLam, nhanvien_calam, HoaDon, ThanhToan
from app.services import ai_service, appointment_service, package_service as ps


class FakeGemini:
    """Trả lần lượt các response dựng sẵn và ghi lại payload để kiểm tra."""

    def __init__(self, *responses):
        self.responses, self.payloads = list(responses), []

    def __call__(self, payload):
        self.payloads.append(json.loads(json.dumps(payload)))
        if not self.responses:
            return text('Xong.')
        item = self.responses.pop(0)
        return item(payload) if callable(item) else item


def text(value):
    return {'candidates': [{'content': {'role': 'model', 'parts': [{'text': value}]}}]}


def call(name, **args):
    return {'candidates': [{'content': {'role': 'model', 'parts': [{'functionCall': {'name': name, 'args': args}}]}}]}


def tool_results(payload):
    """functionResponse cuối cùng mà server gửi lại cho model."""
    return [p['functionResponse'] for p in payload['contents'][-1]['parts'] if 'functionResponse' in p]


@pytest.fixture
def ai_app(app, monkeypatch):
    app.config['GEMINI_API_KEY'] = 'test-key-not-real'
    monkeypatch.setattr(appointment_service, 'send_appointment_confirmation_email_async', lambda *a: None)
    with app.app_context():
        services = [DichVu(tendv='Massage thư giãn', gia=300000, thoiluong=60, active=True, mota='Massage body'),
                    DichVu(tendv='Chăm sóc da mụn', gia=450000, thoiluong=60, active=True),
                    DichVu(tendv='Dịch vụ đã ngừng', gia=1, thoiluong=30, active=False)]
        db.session.add_all(services)
        day = ps.local_now().date() + timedelta(days=2)
        shift = CaLam(ngay=day, giobatdau=time(8), gioketthuc=time(18), sogio=10)
        db.session.add(shift); db.session.flush()
        db.session.execute(nhanvien_calam.insert().values(manv=app.config['TEST_STAFF_ID'], maca=shift.maca))
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        customer.hoten, customer.sdt, customer.email = 'Nguyễn Thị Lan', '0912345678', 'lan@example.com'
        db.session.commit()
        return dict(massage=services[0].madv, acne=services[1].madv, stopped=services[2].madv,
                    slot=f'{day.isoformat()}T09:00', day=day.isoformat())


def chat(client, headers, message, history=None):
    return client.post('/api/ai/chat', headers=headers, json={'message': message, 'history': history or []})


# 1) Không key -> báo cấu hình rõ; app core vẫn chạy
def test_without_key_ai_reports_configuration_and_core_still_works(app, client, customer_auth_headers, admin_auth_headers):
    app.config['GEMINI_API_KEY'] = ''
    r = chat(client, customer_auth_headers, 'Có dịch vụ gì?')
    assert r.status_code == 503 and 'GEMINI_API_KEY' in r.json['msg'] and r.json['configured'] is False
    status = client.get('/api/ai/status').json
    assert {key: status[key] for key in ('success', 'configured', 'model')} == {'success': True, 'configured': False, 'model': None}
    assert status['conversation_kind'] == 'anonymous' and status['conversation_scope']
    assert client.post('/api/ai/business-summary', headers=admin_auth_headers, json={}).status_code == 503
    assert client.get('/api/services').status_code == 200
    assert client.get('/api/dashboard/stats', headers=admin_auth_headers).status_code == 200


# 2) Tool danh sách dịch vụ đúng DB
def test_service_tool_matches_database(ai_app, app, client, customer_auth_headers, monkeypatch):
    fake = FakeGemini(call('get_available_services_tool'), text('Bin Spa có Massage thư giãn 300.000đ.'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    r = chat(client, customer_auth_headers, 'Spa có dịch vụ gì, giá bao nhiêu?')
    assert r.status_code == 200 and r.json['tools_used'] == ['get_available_services_tool']
    result = tool_results(fake.payloads[1])[0]['response']['result']
    with app.app_context():
        expected = {s.madv: int(s.gia) for s in DichVu.query.filter(DichVu.active.isnot(False)).all()}
    assert {s['madv']: s['gia_vnd'] for s in result['services']} == expected
    assert ai_app['stopped'] not in expected


# 3) Ngoài scope -> không gọi booking
def test_medical_question_is_refused_without_gemini_or_booking(ai_app, app, client, customer_auth_headers, monkeypatch):
    fake = FakeGemini()
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    r = chat(client, customer_auth_headers, 'Tôi bị nấm da, kê thuốc gì để bôi?')
    assert r.status_code == 200 and r.json['guarded'] and 'bác sĩ da liễu' in r.json['reply']
    assert fake.payloads == [] and r.json['draft'] is None


def test_off_topic_answer_from_model_does_not_book(ai_app, app, client, customer_auth_headers, monkeypatch):
    fake = FakeGemini(text('Xin lỗi, mình chỉ hỗ trợ dịch vụ Bin Spa. Bạn muốn tìm hiểu massage không?'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    r = chat(client, customer_auth_headers, 'Giá vàng hôm nay bao nhiêu?')
    assert r.json['tools_used'] == [] and r.json['draft'] is None
    assert 'PHẠM VI' in fake.payloads[0]['system_instruction']['parts'][0]['text']
    with app.app_context():
        assert AIBookingDraft.query.count() == 0 and LichHen.query.count() == 0


# 4) Thiếu giờ -> hỏi lại, không ghi DB
def test_missing_time_asks_again_and_writes_nothing(ai_app, app, client, customer_auth_headers, monkeypatch):
    fake = FakeGemini(call('create_booking_draft_tool', madv_list=[ai_app['massage']], ngaygio=ai_app['day']),
                      text('Bạn muốn đến lúc mấy giờ?'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    r = chat(client, customer_auth_headers, 'Đặt massage thư giãn chiều mai')
    result = tool_results(fake.payloads[1])[0]['response']['result']
    assert result['ok'] is False and result['need'] == 'ngaygio'
    assert r.json['draft'] is None and 'mấy giờ' in r.json['reply']
    with app.app_context():
        assert AIBookingDraft.query.count() == 0 and LichHen.query.count() == 0


def _make_draft(client, headers, ai_app, monkeypatch, services=None):
    fake = FakeGemini(call('create_booking_draft_tool', madv_list=services or [ai_app['massage']], ngaygio=ai_app['slot']),
                      text('Mình đã tạo bản nháp, bạn bấm Xác nhận đặt lịch nhé.'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    r = chat(client, headers, 'Đặt massage thư giãn và chăm sóc da mụn 9 giờ sáng ngày kia')
    assert r.status_code == 200 and r.json['draft'], r.json
    return r.json['draft']


# 5) Draft -> chưa có LichHen; giá lấy DB
def test_draft_does_not_create_appointment(ai_app, app, client, customer_auth_headers, monkeypatch):
    draft = _make_draft(client, customer_auth_headers, ai_app, monkeypatch, [ai_app['massage'], ai_app['acne']])
    assert draft['tong_tien_vnd'] == 750000 and draft['can_xac_nhan'] is True
    with app.app_context():
        assert LichHen.query.count() == 0
        assert db.session.get(AIBookingDraft, draft['draft_id']).status == 'draft'


# 6 + 7) Confirm -> đúng 1 LichHen; confirm lại idempotent
def test_confirm_creates_exactly_one_appointment_and_is_idempotent(ai_app, app, client, customer_auth_headers, monkeypatch):
    draft = _make_draft(client, customer_auth_headers, ai_app, monkeypatch)
    first = client.post('/api/ai/booking/confirm', headers=customer_auth_headers, json={'draft_id': draft['draft_id'], 'health': {'conditions': ['none']}})
    assert first.status_code == 201, first.json
    second = client.post('/api/ai/booking/confirm', headers=customer_auth_headers, json={'draft_id': draft['draft_id'], 'health': {'conditions': ['none']}})
    assert second.status_code == 200 and second.json['created'] is False
    assert second.json['draft']['malh'] == first.json['appointment']['malh']
    with app.app_context():
        assert LichHen.query.count() == 1
        apt = LichHen.query.one()
        assert apt.booking_source == 'ai' and apt.makh == app.config['TEST_CUSTOMER_ID']


# Câu hỏi sức khỏe trước khi đặt: bắt buộc trả lời; có tình trạng thì cảnh báo, khách vẫn đặt được và KTV thấy ghi chú
def _confirm(client, headers, draft, **body):
    return client.post('/api/ai/booking/confirm', headers=headers, json=dict(draft_id=draft['draft_id'], **body))


def test_confirm_requires_a_health_answer(ai_app, app, client, customer_auth_headers, monkeypatch):
    draft = _make_draft(client, customer_auth_headers, ai_app, monkeypatch)
    for health in (None, {}, {'conditions': []}, {'conditions': ['none', 'pregnant']}, {'conditions': ['made_up']}):
        r = _confirm(client, customer_auth_headers, draft, **({'health': health} if health is not None else {}))
        assert r.status_code == 400 and 'sức khỏe' in r.json['msg'], (health, r.json)
    with app.app_context():
        assert LichHen.query.count() == 0
        assert db.session.get(AIBookingDraft, draft['draft_id']).status == 'draft'


def test_declared_condition_warns_first_then_books_with_a_staff_note(ai_app, app, client, customer_auth_headers, monkeypatch):
    with app.app_context():
        db.session.get(DichVu, ai_app['acne']).mota = 'Peel da và laser vi điểm làm sạch mụn'
        db.session.get(DichVu, ai_app['acne']).health_advice = 'Không phù hợp với người đang mang thai hoặc cho con bú.'
        db.session.commit()
    draft = _make_draft(client, customer_auth_headers, ai_app, monkeypatch, [ai_app['acne']])
    assert draft['dich_vu'][0]['loi_khuyen_suc_khoe'] == 'Không phù hợp với người đang mang thai hoặc cho con bú.'
    health = {'conditions': ['pregnant', 'allergy'], 'detail': 'Dị ứng tinh dầu [oải hương]'}

    warned = _confirm(client, customer_auth_headers, draft, health=health)
    assert warned.status_code == 200 and warned.json['needs_acknowledgement'] is True and warned.json['created'] is False
    notice = warned.json['notice']
    assert 'Đang mang thai' in notice and 'Chăm sóc da mụn' in notice and 'laser' in notice and 'nhân viên tư vấn' in notice
    assert 'Lời khuyên của Bin Spa: Chăm sóc da mụn: Không phù hợp với người đang mang thai hoặc cho con bú.' in notice
    with app.app_context():
        assert LichHen.query.count() == 0
        assert db.session.get(AIBookingDraft, draft['draft_id']).status == 'draft'

    booked = _confirm(client, customer_auth_headers, draft, health=health, acknowledged=True)
    assert booked.status_code == 201, booked.json
    with app.app_context():
        note = LichHen.query.one().ghichu
    assert '⚠ SỨC KHỎE' in note and 'Đang mang thai' in note and 'Dị ứng tinh dầu oải hương' in note
    assert 'laser' in note and 'vẫn xác nhận đặt' in note and 'KTV hỏi lại' in note
    assert 'Lời khuyên dịch vụ: Chăm sóc da mụn: Không phù hợp với người đang mang thai' in note


def test_no_condition_books_directly_and_records_the_answer(ai_app, app, client, customer_auth_headers, monkeypatch):
    draft = _make_draft(client, customer_auth_headers, ai_app, monkeypatch)
    r = _confirm(client, customer_auth_headers, draft, health={'conditions': ['none'], 'detail': 'bỏ qua'})
    assert r.status_code == 201, r.json
    with app.app_context():
        note = LichHen.query.one().ghichu
    assert 'không có tình trạng cần lưu ý' in note and 'bỏ qua' not in note


def test_chat_prompt_asks_about_health_before_suggesting():
    prompt = ai_service.system_prompt({'kind': 'customer', 'makh': 1})
    assert 'SỨC KHỎE' in prompt and 'mang thai' in prompt and 'nhân viên tư vấn' in prompt


# 8) Customer A không confirm draft B
def test_other_customer_cannot_confirm_draft(ai_app, app, client, customer_auth_headers, monkeypatch):
    draft = _make_draft(client, customer_auth_headers, ai_app, monkeypatch)
    with app.app_context():
        other = KhachHang(hoten='Khách B', taikhoan='khach_b_ai', matkhau='x')
        db.session.add(other); db.session.commit()
        token = create_access_token(identity=f'customer:{other.makh}')
    r = client.post('/api/ai/booking/confirm', headers={'Authorization': f'Bearer {token}'}, json={'draft_id': draft['draft_id'], 'health': {'conditions': ['none']}})
    assert r.status_code == 403
    with app.app_context():
        assert LichHen.query.count() == 0


def test_expired_draft_and_anonymous_cannot_book(ai_app, app, client, customer_auth_headers, monkeypatch):
    draft = _make_draft(client, customer_auth_headers, ai_app, monkeypatch)
    with app.app_context():
        row = db.session.get(AIBookingDraft, draft['draft_id'])
        row.expires_at = row.created_at - timedelta(minutes=1)
        db.session.commit()
    assert client.post('/api/ai/booking/confirm', headers=customer_auth_headers, json={'draft_id': draft['draft_id'], 'health': {'conditions': ['none']}}).status_code == 410
    fake = FakeGemini(call('create_booking_draft_tool', madv_list=[ai_app['massage']], ngaygio=ai_app['slot']), text('Bạn cần đăng nhập.'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    r = client.post('/api/ai/chat', json={'message': 'Đặt massage'})
    assert r.status_code == 200 and r.json['draft'] is None
    # Khách ẩn danh: model thậm chí không được khai báo tool tạo nháp.
    declared = [d['name'] for d in fake.payloads[0]['tools'][0]['function_declarations']]
    assert 'create_booking_draft_tool' not in declared


# 9) availability dùng appointment_service
def test_availability_tool_uses_appointment_service(ai_app, app, client, customer_auth_headers, monkeypatch):
    seen = []
    real = appointment_service.get_available_staff_for_booking
    monkeypatch.setattr(appointment_service, 'get_available_staff_for_booking',
                        lambda *a, **k: seen.append(a) or real(*a, **k))
    fake = FakeGemini(call('check_availability_tool', madv_list=[ai_app['massage']], ngaygio=ai_app['slot']), text('Còn chỗ.'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    chat(client, customer_auth_headers, 'Ngày kia 9h còn chỗ không?')
    result = tool_results(fake.payloads[1])[0]['response']['result']
    assert seen and result['available'] is True and result['ky_thuat_vien_trong']
    assert '09:00' in result['gio_con_trong_trong_ngay']


# 10) business-summary chặn customer; tool số liệu không mở cho khách
def test_business_summary_blocks_customer(ai_app, app, client, customer_auth_headers, staff_auth_headers, monkeypatch):
    assert client.post('/api/ai/business-summary', headers=customer_auth_headers, json={}).status_code == 403
    assert client.post('/api/ai/business-summary', headers=staff_auth_headers, json={}).status_code == 403
    fake = FakeGemini(call('get_business_metrics_tool'), text('Không có quyền.'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    chat(client, customer_auth_headers, 'Doanh thu tháng này bao nhiêu?')
    declared = [d['name'] for d in fake.payloads[0]['tools'][0]['function_declarations']]
    assert 'get_business_metrics_tool' not in declared
    result = tool_results(fake.payloads[1])[0]['response']['result']
    assert result['ok'] is False and 'revenue' not in result


def test_business_summary_separates_facts_and_drops_invented_numbers(ai_app, app, client, admin_auth_headers, monkeypatch):
    with app.app_context():
        invoice = HoaDon(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'], tongtien=300000, trangthai='Đã thanh toán')
        db.session.add(invoice); db.session.flush()
        db.session.add(ThanhToan(mahd=invoice.mahd, sotien=300000, phuongthuc='Tiền mặt', ngaythanhtoan=ps.local_now()))
        db.session.commit()
    answer = {'summary': 'Thực thu đạt 300.000đ. Doanh thu sẽ tăng 45% tháng sau.',
              'suggestions': ['Đẩy mạnh combo massage cho khách mới.', 'Mục tiêu đạt 9.999.999đ trong tuần.']}
    fake = FakeGemini(text(json.dumps(answer, ensure_ascii=False)))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    today = ps.local_now().date().isoformat()
    r = client.post('/api/ai/business-summary', headers=admin_auth_headers, json={'from': today, 'to': today})
    assert r.status_code == 200, r.json
    body = r.json
    assert any('300.000đ' in f for f in body['facts'])
    assert body['summary'] == 'Thực thu đạt 300.000đ.'           # câu chứa 45% bị loại
    assert body['suggestions'] == ['Đẩy mạnh combo massage cho khách mới.']
    assert body['removed_unverified'] == 2
    sent = fake.payloads[0]['contents'][0]['parts'][0]['text']
    for key in ('revenue', 'appointments', 'cancellation_rate_percent', 'top_services', 'avg_invoice_vnd', 'new_customers'):
        assert key in sent
    assert 'Nguyễn Thị Lan' not in sent and '0912345678' not in sent


# 11) Không gửi raw PII cho Gemini
def test_no_raw_pii_sent_to_gemini(ai_app, app, client, customer_auth_headers, monkeypatch):
    fake = FakeGemini(call('create_booking_draft_tool', madv_list=[ai_app['massage']], ngaygio=ai_app['slot'],
                           note='gọi 0912345678'), text('Đã tạo bản nháp.'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    chat(client, customer_auth_headers, 'Tôi là Nguyễn Thị Lan, sđt 0912 345 678, email lan@example.com, đặt massage thư giãn',
         history=[{'role': 'user', 'text': 'Liên hệ +84912345678'}])
    sent = json.dumps(fake.payloads, ensure_ascii=False)
    for secret in ('Nguyễn Thị Lan', '0912345678', '0912 345 678', 'lan@example.com', '+84912345678'):
        assert secret not in sent, secret
    assert '[SĐT đã ẩn]' in sent and '[email đã ẩn]' in sent and '[tên khách]' in sent
    with app.app_context():
        assert '0912345678' not in (AIBookingDraft.query.one().note or '')


def test_manager_can_use_metrics_tool_in_chat(ai_app, app, client, admin_auth_headers, monkeypatch):
    fake = FakeGemini(call('get_business_metrics_tool'), text('Tóm tắt.'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    r = chat(client, admin_auth_headers, 'Doanh thu 30 ngày qua?')
    result = tool_results(fake.payloads[1])[0]['response']['result']
    assert r.status_code == 200 and result['ok'] is True and 'revenue' in result


def test_upstream_auth_error_is_reported_without_key(ai_app, app, client, customer_auth_headers, monkeypatch, caplog):
    class Resp:
        status_code = 403
        def json(self):
            return {'error': {'status': 'PERMISSION_DENIED'}}
    monkeypatch.setattr(ai_service.requests, 'post', lambda *a, **k: Resp())
    r = chat(client, customer_auth_headers, 'Có dịch vụ gì?')
    assert r.status_code == 503 and 'không hợp lệ' in r.json['msg']
    assert 'test-key-not-real' not in caplog.text and 'test-key-not-real' not in json.dumps(r.json)


def test_input_validation(ai_app, client, customer_auth_headers):
    assert chat(client, customer_auth_headers, '').status_code == 400
    assert chat(client, customer_auth_headers, 'x' * 1001).status_code == 400


def test_overloaded_model_falls_back(ai_app, app, client, customer_auth_headers, monkeypatch):
    app.config['GEMINI_FALLBACK_MODELS'] = 'backup-model'
    calls = []

    class Resp:
        def __init__(self, code, body):
            self.status_code, self._body = code, body
        def json(self):
            return self._body

    def fake_post(url, **kwargs):
        calls.append(url.split('/models/')[1].split(':')[0])
        if 'backup-model' in url:
            return Resp(200, text('Xin chào từ model dự phòng.'))
        return Resp(503, {'error': {'status': 'UNAVAILABLE'}})
    monkeypatch.setattr(ai_service.requests, 'post', fake_post)
    monkeypatch.setattr(ai_service.time, 'sleep', lambda s: None)
    r = chat(client, customer_auth_headers, 'Xin chào')
    assert r.status_code == 200 and 'dự phòng' in r.json['reply']
    assert calls == [app.config['GEMINI_MODEL'], 'backup-model']


def test_chat_deadline_bounds_retries_across_provider_calls(ai_app, app, client, monkeypatch):
    clock, calls = [0], []
    monkeypatch.setattr(ai_service.time, 'monotonic', lambda: clock[0])
    def slow_post(url, **kwargs):
        calls.append(kwargs['timeout'])
        clock[0] += 23
        raise ai_service.requests.Timeout()
    monkeypatch.setattr(ai_service.requests, 'post', slow_post)
    response = client.post('/api/ai/chat', json={'message': 'Spa có dịch vụ gì?'})
    assert response.status_code == 504
    assert len(calls) == 1 and sum(calls[0]) <= 22
    with app.app_context():
        assert LichHen.query.count() == 0


def test_invalid_provider_json_is_a_controlled_error(ai_app, client, monkeypatch):
    class Response:
        status_code = 200
        def json(self): raise ValueError('invalid JSON')
    monkeypatch.setattr(ai_service.requests, 'post', lambda *a, **k: Response())
    response = client.post('/api/ai/chat', json={'message': 'Xin chào'})
    assert response.status_code == 502 and response.json['success'] is False


def test_general_need_is_consulted_before_any_draft(ai_app, app, client, customer_auth_headers, monkeypatch):
    """"Nặn mụn 1h chiều nay" is a need, not a service: the assistant presents options and the customer chooses."""
    fake = FakeGemini(call('create_booking_draft_tool', madv_list=[ai_app['acne']], ngaygio=ai_app['slot']),
                      text('Bin Spa có Chăm sóc da mụn (450.000đ, 60 phút) cho mụn không viêm. Bạn muốn chọn dịch vụ này không?'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    first = chat(client, customer_auth_headers, 'Tôi muốn đặt lịch nặn mụn 1h chiều nay')
    result = tool_results(fake.payloads[1])[0]['response']['result']
    assert result['ok'] is False and result['need'] == 'service_choice' and 'Chăm sóc da mụn' in result['message']
    assert first.status_code == 200 and first.json['draft'] is None and 'Chăm sóc da mụn' in first.json['reply']
    with app.app_context():
        assert AIBookingDraft.query.count() == 0

    # The service the assistant presented may now be booked.
    history = [dict(role='user', text='Tôi muốn đặt lịch nặn mụn 1h chiều nay'), dict(role='model', text=first.json['reply'])]
    monkeypatch.setattr(ai_service, 'call_gemini', FakeGemini(
        call('create_booking_draft_tool', madv_list=[ai_app['acne']], ngaygio=ai_app['slot'])))
    second = chat(client, customer_auth_headers, 'Ok, đặt dịch vụ đó', history)
    assert second.json['draft'] and second.json['draft']['dich_vu'][0]['madv'] == ai_app['acne']


def test_unchosen_services_matches_whole_names_without_accents(ai_app, app):
    conversation = [dict(role='user', parts=[dict(text='đặt **CHĂM SÓC DA MỤN**, và massage')])]
    with app.app_context():
        assert ai_service.unchosen_services(conversation, [ai_app['acne']]) == []
        assert ai_service.unchosen_services(conversation, [ai_app['massage']]) == ['Massage thư giãn']
        assert ai_service.unchosen_services(conversation, ['x']) == []


def test_customer_skin_history_tool(ai_app, app):
    from datetime import datetime
    from app.skin_models import SkinAnalysis
    customer = dict(kind='customer', makh=app.config['TEST_CUSTOMER_ID'])
    with app.app_context():
        app.config['SKIN_ANALYSIS_ENABLED'] = True
        db.session.add_all([SkinAnalysis(makh=customer['makh'], status='ok', lesion_count=5, confident_count=4,
                                         type_counts={'open_comedo': 3, 'papule': 1, 'bogus': 9}, result={},
                                         consent_version='v', consent_at=datetime(2026, 12, 1), created_at=datetime(2026, 12, 2)),
                            SkinAnalysis(makh=customer['makh'], status='location_only', lesion_count=2, confident_count=0,
                                         type_counts={}, result={}, consent_version='v', consent_at=datetime(2026, 12, 1),
                                         created_at=datetime(2026, 12, 3))])
        db.session.commit()
        result = ai_service.run_tool('get_my_skin_analyses_tool', {}, customer)
        assert result['ok'] and result['skin_analysis_url'] == '/skin-analysis'
        latest, older = result['analyses']
        assert latest['ngay'] == '03/12/2026' and latest['du_lieu_phan_loai'] is False
        assert older['so_vung_theo_loai'] == [dict(loai='Mụn đầu đen', so_vung=3), dict(loai='Sẩn viêm', so_vung=1)]
        assert ai_service.run_tool('get_my_skin_analyses_tool', {}, {'kind': 'anonymous'})['ok'] is False
        app.config['SKIN_ANALYSIS_ENABLED'] = False
        assert ai_service.run_tool('get_my_skin_analyses_tool', {}, customer)['enabled'] is False


def test_catalog_tool_and_prompt_carry_the_spa_health_advice(ai_app, app):
    with app.app_context():
        db.session.get(DichVu, ai_app['acne']).health_advice = 'Không phù hợp khi đang mang thai.'
        db.session.commit()
        rows = {row['madv']: row for row in ai_service.run_tool('get_available_services_tool', {}, {'kind': 'anonymous'})['services']}
        assert rows[ai_app['acne']]['loi_khuyen_suc_khoe'] == 'Không phù hợp khi đang mang thai.'
        assert rows[ai_app['massage']]['loi_khuyen_suc_khoe'] is None
        prompt = ai_service.system_prompt({'kind': 'customer', 'makh': 1})
    assert 'TƯ VẤN TRƯỚC KHI ĐẶT' in prompt and 'get_my_skin_analyses_tool' in prompt and '/skin-analysis' in prompt
    assert 'loi_khuyen_suc_khoe' in prompt and 'KHÔNG tạo bản nháp ngay' in prompt
