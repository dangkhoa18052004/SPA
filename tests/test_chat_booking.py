"""Technician booking is limited to customers with a currently assigned conversation."""
from datetime import timedelta

import pytest

from app.extensions import db
from app.models import Hoithoai, KhachHang, LichHen, NhanVien
from test_phase4_packages_care import package_data


@pytest.fixture
def chat_booking(app, package_data):
    with app.app_context():
        thread = Hoithoai(makh=package_data['customer'], manv=app.config['TEST_STAFF_ID'])
        other = KhachHang(hoten='Other chat customer', taikhoan='chat_booking_other', matkhau='test', trangthai='active')
        db.session.add_all([thread, other])
        db.session.flush()
        db.session.add(Hoithoai(makh=other.makh, manv=app.config['TEST_STAFF2_ID']))
        db.session.commit()
        return dict(package_data, conversation_id=thread.maht, other_customer=other.makh)


def body(data, **changes):
    return dict(makh=data['customer'], madv_list=[data['service']],
                ngaygio=data['slot'].strftime('%Y-%m-%dT%H:%M'), ghichu='Đặt từ hội thoại', **changes)


def endpoints(data, customer=None):
    customer = customer or data['customer']
    day = data['slot'].date().isoformat()
    return [f'/api/admin/service-prices?makh={customer}',
            f'/api/admin/appointments/customers/{customer}/treatments',
            f"/api/admin/staff/available?makh={customer}&ngaygio={data['slot'].strftime('%Y-%m-%dT%H:%M')}&madv_list={data['service']}",
            f'/api/admin/appointments?makh={customer}&start_date={day}&end_date={day}']


def test_assigned_technician_can_book_exact_customer_and_service(app, client, staff_auth_headers, chat_booking):
    for endpoint in endpoints(chat_booking):
        response = client.get(endpoint, headers=staff_auth_headers)
        assert response.status_code == 200, (endpoint, response.json)
    response = client.post('/api/admin/appointments', headers=staff_auth_headers, json=body(chat_booking))
    assert response.status_code == 201, response.json
    appointment_id = response.json['malh']
    with app.app_context():
        appointment = db.session.get(LichHen, appointment_id)
        assert appointment.makh == chat_booking['customer']
        assert [detail.madv for detail in appointment.chitiet] == [chat_booking['service']]
        assert appointment.created_by_staff == app.config['TEST_STAFF_ID']
    recovered = client.get(endpoints(chat_booking)[-1], headers=staff_auth_headers).json
    assert [row['malh'] for row in recovered] == [appointment_id]
    assert set(recovered[0]) == {'malh', 'makh', 'ngaygio'}


def test_customer_tampering_and_unscoped_queries_are_denied(app, client, staff_auth_headers, chat_booking):
    for endpoint in endpoints(chat_booking, chat_booking['other_customer']):
        assert client.get(endpoint, headers=staff_auth_headers).status_code == 403, endpoint
    payload = body(chat_booking)
    payload['makh'] = chat_booking['other_customer']
    assert client.post('/api/admin/appointments', headers=staff_auth_headers, json=payload).status_code == 403
    assert client.get('/api/admin/appointments', headers=staff_auth_headers).status_code == 403
    assert client.get('/api/admin/staff/available', headers=staff_auth_headers).status_code == 403
    with app.app_context():
        assert LichHen.query.count() == 0


@pytest.mark.parametrize('invalid', ['fraction', 'boolean', 'missing'])
def test_customer_identity_is_not_coerced_to_an_assigned_customer(client, staff_auth_headers, chat_booking, invalid):
    payload = body(chat_booking)
    payload['makh'] = {'fraction': chat_booking['customer'] + 0.5, 'boolean': True, 'missing': None}[invalid]
    assert client.post('/api/admin/appointments', headers=staff_auth_headers, json=payload).status_code == 403


@pytest.mark.parametrize('change', ['reassigned', 'unassigned', 'disabled'])
def test_current_assignment_and_account_status_are_rechecked(app, client, staff_auth_headers, chat_booking, change):
    assert client.get(endpoints(chat_booking)[0], headers=staff_auth_headers).status_code == 200
    with app.app_context():
        conversation = db.session.get(Hoithoai, chat_booking['conversation_id'])
        if change == 'disabled':
            db.session.get(NhanVien, app.config['TEST_STAFF_ID']).trangthai = False
        else:
            conversation.manv = app.config['TEST_STAFF2_ID'] if change == 'reassigned' else None
        db.session.commit()
    for endpoint in endpoints(chat_booking):
        assert client.get(endpoint, headers=staff_auth_headers).status_code == 403, endpoint
    assert client.post('/api/admin/appointments', headers=staff_auth_headers, json=body(chat_booking)).status_code == 403


def test_reconciliation_hides_other_staff_creations_and_rejects_broad_ranges(app, client, staff_auth_headers, chat_booking):
    with app.app_context():
        rows = [LichHen(makh=chat_booking['customer'], manv=app.config['TEST_STAFF_ID'],
                       ngaygio=chat_booking['slot'] + timedelta(hours=i), trangthai='confirmed',
                       created_by_staff=actor, ghichu='Private note')
                for i, actor in enumerate([app.config['TEST_ADMIN_ID'], app.config['TEST_STAFF_ID']])]
        db.session.add_all(rows)
        db.session.commit()
        expected = rows[1].malh
    response = client.get(endpoints(chat_booking)[-1], headers=staff_auth_headers)
    assert response.status_code == 200 and [row['malh'] for row in response.json] == [expected]
    assert 'Private note' not in str(response.json)
    day = chat_booking['slot'].date()
    for params in ('start_date=bad&end_date=bad', f'start_date={day}&end_date={day + timedelta(days=1)}'):
        assert client.get(f"/api/admin/appointments?makh={chat_booking['customer']}&{params}", headers=staff_auth_headers).status_code == 400
