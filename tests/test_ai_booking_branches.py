"""End-to-end AI booking decisions with a simulated provider."""
from uuid import uuid4

import pytest
from flask import g

from app.extensions import db
from app.models import AIBookingDraft, Branch, BranchMembership, CaLam, LichHen, NhanVien
from app.services import ai_chat_jobs, ai_service
from test_ai_booking_agent import ai_app, FakeGemini, call, chat


@pytest.fixture(autouse=True)
def service_already_chosen(monkeypatch):
    # These tests cover branch and staff choices; choosing the service is tested in test_ai_booking_agent.
    monkeypatch.setattr(ai_service, 'unchosen_services', lambda conversation, madv_list: [])


@pytest.fixture
def sites(app, ai_app):
    with app.app_context():
        staff = db.session.get(NhanVien, app.config['TEST_STAFF_ID'])
        staff.hoten = 'Nguyễn Văn An'
        db.session.add_all([Branch(id=1, name='Hoa Lan', address='12 Nguyễn Huệ'),
                            Branch(id=3, name='Đã đóng', active=False),
                            Branch(id=9, name='Hoa Mai', address='25 Lê Lợi')])
        db.session.flush()
        CaLam.query.one().branch_id = 9
        db.session.add(BranchMembership(staff_id=staff.manv, branch_id=9))
        db.session.commit()
        return dict(madv_list=[ai_app['massage']], ngaygio=ai_app['slot'])


def test_ask_then_confirm_only_selected_branch(app, sites, client, customer_auth_headers, monkeypatch):
    fake = FakeGemini(call('create_booking_draft_tool', **sites, branch_id=9, manv=app.config['TEST_STAFF_ID']),
                      call('create_booking_draft_tool', **sites, ten_ktv='null'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    msg = 'Đặt massage ngày kia lúc 9h'
    first = chat(client, customer_auth_headers, msg).json
    assert not first['draft'] and [b['id'] for b in first['branches']] == [1, 9]
    assert '25 Lê Lợi' in first['reply']
    with app.app_context():
        assert not AIBookingDraft.query.count()
    history = [dict(role='user', text=msg), dict(role='model', text=first['reply'])]
    draft = chat(client, customer_auth_headers, '2', history).json['draft']
    assert (draft['branch_id'], draft['branch_name'], draft['branch_address']) == (9, 'Hoa Mai', '25 Lê Lợi')
    assert draft['ky_thuat_vien'] == 'Spa tự sắp xếp' and len(fake.payloads) == 2
    result = client.post('/api/ai/booking/confirm', headers=customer_auth_headers,
                         json=dict(draft_id=draft['draft_id'], health={'conditions': ['none']}, branch_id=1))
    assert result.status_code == 201
    with app.app_context():
        assert LichHen.query.one().branch_id == AIBookingDraft.query.one().branch_id == 9


def test_staff_selects_own_branch_and_survives_confirmation(app, sites, client, customer_auth_headers, monkeypatch):
    fake = FakeGemini(call('create_booking_draft_tool', **sites, ten_ktv='An'))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    draft = chat(client, customer_auth_headers, 'Đặt massage với nhân viên An ngày kia 9h').json['draft']
    assert (draft['branch_id'], draft['ky_thuat_vien']) == (9, 'Nguyễn Văn An')
    assert client.post('/api/ai/booking/confirm', headers=customer_auth_headers,
                       json=dict(draft_id=draft['draft_id'], health={'conditions': ['none']})).status_code == 201
    with app.app_context():
        apt = LichHen.query.one()
        assert (apt.branch_id, apt.manv) == (9, app.config['TEST_STAFF_ID'])


@pytest.mark.parametrize('queued', [False, True])
def test_staff_followup_keeps_the_same_draft(app, sites, client, customer_auth_headers, monkeypatch, queued):
    app.config.update(AI_CHAT_JOBS_ENABLED=queued, AI_CHAT_INLINE_WORKER_ENABLED=False)
    fake = FakeGemini(call('create_booking_draft_tool', **sites))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    original = chat(client, customer_auth_headers, 'Tôi chọn cơ sở #9 (Hoa Mai).').json
    draft = original['draft']
    history = [dict(role='model', text=original['reply'], draft_id=draft['draft_id'])]

    def followup(message):
        if not queued:
            return chat(client, customer_auth_headers, message, history).json
        payload = dict(request_id=str(uuid4()), message=message, history=history)
        response = client.post('/api/ai/chat/jobs', headers=customer_auth_headers, json=payload)
        assert response.status_code == 200 and response.json['status'] == 'SUCCEEDED'
        assert client.post('/api/ai/chat/jobs', headers=customer_auth_headers, json=payload).json == response.json
        return response.json['result']

    question = 'có nhân viên nào trong khung giờ đó liệt kê cho tôi chọn'
    listed = followup(question)
    assert 'Hoa Mai' in listed['reply'] and '09:00' in listed['reply'] and not listed['draft']
    assert listed['staff_options'] == [dict(manv=app.config['TEST_STAFF_ID'], hoten='Nguyễn Văn An')]
    history.extend([dict(role='user', text=question), dict(role='model', text=listed['reply'])])
    selected = followup(f"Tôi chọn kỹ thuật viên Nguyễn Văn An (#{app.config['TEST_STAFF_ID']})." if queued else '1')
    assert selected['draft']['ky_thuat_vien'] == 'Nguyễn Văn An'
    for field in ('draft_id', 'branch_id', 'ngaygio', 'dich_vu', 'tong_tien_vnd'):
        assert selected['draft'][field] == draft[field]
    assert len(fake.payloads) == 1
    with app.app_context():
        assert AIBookingDraft.query.one().manv == app.config['TEST_STAFF_ID']
        assert LichHen.query.count() == 0
    confirmation = client.post('/api/ai/booking/confirm', headers=customer_auth_headers,
                               json=dict(draft_id=draft['draft_id'], health={'conditions': ['none']}))
    assert confirmation.status_code == 201
    assert 'không còn hiệu lực' in followup(question)['reply']


def test_staff_followup_rechecks_availability_and_owner(app, sites, client, customer_auth_headers, monkeypatch):
    monkeypatch.setattr(ai_service, 'call_gemini', FakeGemini(call('create_booking_draft_tool', **sites)))
    original = chat(client, customer_auth_headers, 'Tôi chọn cơ sở #9 (Hoa Mai).').json
    history = [dict(role='model', text=original['reply'], draft_id=original['draft']['draft_id'])]
    question = 'Khung giờ đó có kỹ thuật viên nào rảnh?'
    with app.app_context():
        denied = ai_service.chat(question, history, dict(kind='customer', makh=-1))
        assert 'staff_options' not in denied and 'Hoa Mai' not in denied['reply']
    listed = chat(client, customer_auth_headers, question, history).json
    history.extend([dict(role='user', text=question), dict(role='model', text=listed['reply'])])
    with app.app_context():
        CaLam.query.one().branch_id = 1
        db.session.commit()
    result = chat(client, customer_auth_headers, '1', history).json
    assert not result['draft'] and 'Không còn' in result['reply']
    with app.app_context():
        assert AIBookingDraft.query.one().manv is None


def test_staff_conflict_ambiguity_and_unavailable_branch(app, sites, client, customer_auth_headers, monkeypatch):
    fake = FakeGemini(*[call('create_booking_draft_tool', **sites) for _ in range(3)])
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    conflict = chat(client, customer_auth_headers, 'Đặt với nhân viên An ở cơ sở Hoa Lan').json
    assert not conflict['draft'] and 'không làm' in conflict['reply']
    with app.app_context():
        staff = NhanVien(hoten='Lê An', taikhoan='second-an', matkhau='hash', role='staff', trangthai=True,
                         macv=db.session.get(NhanVien, app.config['TEST_STAFF_ID']).macv)
        db.session.add(staff)
        db.session.flush()
        db.session.add(BranchMembership(staff_id=staff.manv, branch_id=1))
        db.session.commit()
        for manv in (None, app.config['TEST_STAFF_ID']):
            result = ai_service.check_availability_tool(**sites, branch_id=1, manv=manv)
            assert not result['available'] and not result['gio_con_trong_trong_ngay']
    msg = 'Đặt với nhân viên An'
    first = chat(client, customer_auth_headers, msg).json
    assert not first['draft'] and len(first['branches']) == 2
    history = [dict(role='user', text=msg), dict(role='model', text=first['reply'])]
    draft = chat(client, customer_auth_headers, 'Tôi chọn cơ sở #9 (Hoa Mai).', history).json['draft']
    assert draft['ky_thuat_vien'] == 'Nguyễn Văn An'
    with app.app_context():
        db.session.get(Branch, 9).active = False
        db.session.commit()
    result = client.post('/api/ai/booking/confirm', headers=customer_auth_headers, json=dict(draft_id=draft['draft_id'], health={'conditions': ['none']}))
    assert result.status_code == 400
    with app.app_context():
        assert not LichHen.query.count() and AIBookingDraft.query.one().status == 'draft'


def test_single_branch_and_background_timeout(app, sites, client, customer_auth_headers, monkeypatch):
    app.config.update(AI_CHAT_JOBS_ENABLED=True, AI_CHAT_INLINE_WORKER_ENABLED=False,
                      GEMINI_MODEL='primary', GEMINI_FALLBACK_MODELS='backup')
    request_id = str(uuid4())
    with app.app_context():
        db.session.get(Branch, 1).active = False
        db.session.commit()
    calls = []
    def post(url, **kwargs):
        calls.append(url)
        assert g.ai_deadline - ai_service.time.monotonic() > 22
        if len(calls) == 1:
            return type('GatewayTimeout', (), {'status_code': 504})()
        body = call('create_booking_draft_tool', **sites)
        return type('Ok', (), {'status_code': 200, 'json': lambda self: body})()
    monkeypatch.setattr(ai_service.requests, 'post', post)
    result = client.post('/api/ai/chat/jobs', headers=customer_auth_headers,
                         json=dict(request_id=request_id, message='Đặt massage ngày kia 9h'))
    assert result.status_code == 202
    with app.app_context():
        assert ai_chat_jobs.process_next() == request_id and len(calls) == 2
        assert AIBookingDraft.query.one().branch_id == 9
    status = client.get('/api/ai/chat/jobs/' + request_id, headers=customer_auth_headers).json
    assert status['status'] == 'SUCCEEDED' and status['result']['draft']['branch_name'] == 'Hoa Mai'
