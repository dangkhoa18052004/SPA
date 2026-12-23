from datetime import timedelta
from uuid import uuid4

import pytest

from app.extensions import db
from app.models import AIBookingDraft, CaLam, DichVu, LichHen, LieuTrinhUsage, TheLieuTrinh
from app.services import ai_service, appointment_service, package_service as packages
from test_ai_booking_agent import ai_app, call, chat, FakeGemini
from test_ai_booking_branches import sites


REQUEST = 'Tôi muốn đặt lịch sử dụng gói dịch vụ combo 10 lần chăm sóc da mặt cơ bản tôi đã mua vào 2h ngày mai'
BRANCH = 'Tôi chọn cơ sở #9 (Hoa Mai).'


@pytest.fixture
def combo(app, sites):
    with app.app_context():
        svc = db.session.get(DichVu, sites['madv_list'][0])
        svc.tendv = 'Chăm sóc da mặt cơ bản'
        CaLam.query.one().ngay = appointment_service.vn_now().date() + timedelta(days=1)
        package = packages.save_package(dict(tengoi='Combo 10 lần chăm sóc da mặt cơ bản',
            giagoi=2000000, items=[dict(madv=svc.madv, total_sessions=10)]))
        sale = packages.create_purchase(package.magoi, app.config['TEST_CUSTOMER_ID'], 'cash',
                                        sale_channel='staff', branch_id=1)
        _, card, _ = packages.confirm_purchase(sale.id, 2000000)
        db.session.commit()
        return dict(card=card.mathe, item=card.items[0].id, package=package.magoi, service=svc.madv)


def test_chat_job_books_prepaid_at_another_branch_once(app, combo, client, customer_auth_headers, monkeypatch):
    app.config.update(AI_CHAT_JOBS_ENABLED=True, AI_CHAT_INLINE_WORKER_ENABLED=False)
    monkeypatch.setattr(ai_service, 'call_gemini', lambda _: pytest.fail('Local booking made a provider call'))
    history = []

    def send(message):
        data = dict(request_id=str(uuid4()), message=message, history=history)
        r = client.post('/api/ai/chat/jobs', json=data, headers=customer_auth_headers)
        assert r.status_code == 200 and r.json['status'] == 'SUCCEEDED', r.json
        assert client.post('/api/ai/chat/jobs', json=data, headers=customer_auth_headers).json == r.json
        reply = r.json['result']
        entry = dict(role='model', text=reply['reply'])
        if reply['draft']:
            entry['draft_id'] = reply['draft']['draft_id']
        history.extend([dict(role='user', text=message), entry])
        return reply

    assert len(send(REQUEST)['branches']) == 2
    draft = send(BRANCH)['draft']
    assert draft['ngaygio'].endswith('T14:00') and draft['branch_id'] == 9
    assert draft['tong_tien_vnd'] == draft['dich_vu'][0]['gia_vnd'] == 0
    assert draft['package_usages'][0]['available_sessions'] == 10
    assert draft['package_usages'][0]['the_item_id'] == combo['item']
    assert send('Có nhân viên nào rảnh giờ đó?')['staff_options']
    updated = send('1')['draft']
    assert updated['package_usages'] == draft['package_usages'] and updated['draft_id'] == draft['draft_id']
    with app.app_context():
        assert not LieuTrinhUsage.query.count() and not LichHen.query.count() and AIBookingDraft.query.count() == 1
    for expected in (201, 200):
        r = client.post('/api/ai/booking/confirm', headers=customer_auth_headers,
                        json=dict(draft_id=draft['draft_id'], health={'conditions': ['none']}, package_usages=[]))
        assert r.status_code == expected, r.json
    with app.app_context():
        assert LichHen.query.one().branch_id == 9
        usage = LieuTrinhUsage.query.one()
        assert usage.the_item_id == combo['item'] and usage.state == 'reserved'
        assert packages.item_counts(usage.item)['available_sessions'] == 9
        appointment_service.cancel_appointment(usage.malh, user_id=app.config['TEST_CUSTOMER_ID'])
        assert packages.item_counts(usage.item)['available_sessions'] == 10


def test_wrong_owner_or_expired_card_cannot_be_used(app, combo, client, customer_auth_headers):
    with app.app_context():
        assert not ai_service.run_tool('get_my_treatments_tool', {}, {'kind':'anonymous'})['ok']
        other = ai_service.run_tool('get_my_treatments_tool', {'makh':app.config['TEST_CUSTOMER_ID']},
                                    {'kind':'customer', 'makh':-1})
        assert other['items'] == []
        card = db.session.get(TheLieuTrinh, combo['card'])
        card.expires_at = appointment_service.vn_now()
        db.session.commit()
    result = chat(client, customer_auth_headers, REQUEST).json
    assert not result['draft'] and 'không có lượt' in result['reply']
    with app.app_context():
        assert not AIBookingDraft.query.count()


def test_card_lost_after_draft_does_not_become_a_retail_booking(app, combo, client, customer_auth_headers):
    draft = chat(client, customer_auth_headers, REQUEST + ' ở cơ sở Hoa Mai').json['draft']
    with app.app_context():
        db.session.get(TheLieuTrinh, combo['card']).status = 'cancelled'
        db.session.commit()
    r = client.post('/api/ai/booking/confirm', headers=customer_auth_headers, json=dict(draft_id=draft['draft_id'], health={'conditions': ['none']}))
    assert r.status_code == 400
    with app.app_context():
        assert not LichHen.query.count() and not LieuTrinhUsage.query.count()
        assert AIBookingDraft.query.one().status == 'draft'


def test_last_available_session_cannot_be_reserved_by_two_drafts(app, combo, client, customer_auth_headers):
    with app.app_context():
        card = db.session.get(TheLieuTrinh, combo['card'])
        card.items[0].total_sessions = 1
        db.session.commit()
    request = 'Đặt lịch dùng gói chăm sóc da mặt cơ bản ở cơ sở Hoa Mai ngày mai lúc '
    drafts = [chat(client, customer_auth_headers, request + hour).json['draft'] for hour in ('9h', '14h')]
    assert all(d['package_usages'][0]['available_sessions'] == 1 for d in drafts)
    for draft, status in zip(drafts, (201, 400)):
        res = client.post('/api/ai/booking/confirm', headers=customer_auth_headers,
                          json={'draft_id': draft['draft_id'], 'health': {'conditions': ['none']}})
        assert res.status_code == status, res.json
    with app.app_context():
        assert LichHen.query.count() == LieuTrinhUsage.query.count() == 1
        assert not ai_service.get_my_treatments_tool(actor={'kind':'customer','makh':app.config['TEST_CUSTOMER_ID']})['items']


def test_provider_tool_uses_owned_item_for_absolute_date(combo, app, client, customer_auth_headers, monkeypatch):
    day = appointment_service.vn_now().date() + timedelta(days=1)
    fake = FakeGemini(call('get_my_treatments_tool'),
                      call('create_booking_draft_tool', madv_list=[99999], ngaygio=f'{day}T14:00',
                           treatment={'the_item_id':-1}))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    request = f"Đặt lịch dùng gói chăm sóc da mặt cơ bản ở cơ sở Hoa Mai lúc 14h ngày {day:%d/%m/%Y}"
    result = chat(client, customer_auth_headers, request).json
    assert result['tools_used'] == ['get_my_treatments_tool', 'create_booking_draft_tool']
    assert result['draft']['package_usages'][0]['the_item_id'] == combo['item']
    assert result['draft']['tong_tien_vnd'] == 0
    with app.app_context():
        assert LieuTrinhUsage.query.count() == 0


def test_duplicate_cards_require_explicit_choice(app, combo, client, customer_auth_headers, monkeypatch):
    with app.app_context():
        sale = packages.create_purchase(combo['package'], app.config['TEST_CUSTOMER_ID'], 'cash')
        _, card, _ = packages.confirm_purchase(sale.id, 2000000)
        db.session.commit()
        selected = card.items[0].id
    fake = FakeGemini(call('create_booking_draft_tool', madv_list=[combo['service']],
                           ngaygio=(appointment_service.vn_now()+timedelta(days=1)).strftime('%Y-%m-%dT14:00')))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    first = chat(client, customer_auth_headers, REQUEST).json
    assert len(first['treatment_options']) == 2 and not first['draft']
    history = [dict(role='user', text=REQUEST), dict(role='model', text=first['reply'])]
    message = f'Tôi chọn liệu trình chăm sóc da (mã lượt #{selected}).'
    second = chat(client, customer_auth_headers, message, history).json
    assert second['branches']
    history.extend([dict(role='user', text=message), dict(role='model', text=second['reply'])])
    result = chat(client, customer_auth_headers, BRANCH, history).json
    assert result['draft']['package_usages'][0]['the_item_id'] == selected
