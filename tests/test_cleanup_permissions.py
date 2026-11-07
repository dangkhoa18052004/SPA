"""Customer privacy and front-desk access agreed for cleanup v1; isolated fixtures only."""
from datetime import datetime

import pytest
from app.extensions import db
from app.models import (KhachHang, NhanVien, LichHen, ChiTietLichHen, DichVu,
                        HoaDon, CustomerRFIDCard, RFIDEnrollment)
from app.services import package_service as packages
from app.services.appointment_service import AppointmentServiceError


@pytest.fixture
def assigned_customers(app):
    with app.app_context():
        other = KhachHang(hoten='Private other customer', taikhoan='other_cleanup',
                         matkhau='unused', sdt='0999999999', email='other@example.test')
        service = DichVu(tendv='Own service', gia=100000, thoiluong=30)
        db.session.add_all([other, service]); db.session.flush()
        ids = []
        for customer, staff in [(app.config['TEST_CUSTOMER_ID'], app.config['TEST_STAFF_ID']),
                                (other.makh, app.config['TEST_STAFF2_ID'])]:
            apt = LichHen(makh=customer, manv=staff, ngaygio=datetime(2026, 11, 7, 10))
            db.session.add(apt); db.session.flush()
            db.session.add(ChiTietLichHen(malh=apt.malh, madv=service.madv))
            ids.append(apt.malh)
        db.session.commit()
        return ids


def test_technician_only_sees_own_customers_name_and_services(app, client, staff_auth_headers, assigned_customers):
    response = client.get('/api/admin/customers/list', headers=staff_auth_headers)
    assert response.status_code == 200
    assert response.json == [dict(makh=app.config['TEST_CUSTOMER_ID'], hoten='Khách hàng Test',
                                  services=[dict(madv=1, tendv='Own service')])]
    own = client.get(f'/api/admin/appointments/{assigned_customers[0]}', headers=staff_auth_headers)
    assert set(own.json['appointment']['khachhang']) == {'makh', 'hoten'}
    assert client.get(f'/api/admin/appointments/{assigned_customers[1]}', headers=staff_auth_headers).status_code == 403
    appointments = client.get('/api/me/appointments', headers=staff_auth_headers).json
    assert all(item['customer_phone'] is None for item in appointments['items'])
    assert client.get('/api/me/appointments?q=0900000002', headers=staff_auth_headers).json['total'] == 0


@pytest.mark.parametrize('role', ['admin', 'manager', 'letan'])
def test_front_desk_keeps_full_customer_access(app, client, admin_auth_headers, assigned_customers, role):
    with app.app_context():
        db.session.get(NhanVien, app.config['TEST_ADMIN_ID']).role = role
        db.session.commit()
    response = client.get('/api/admin/customers/list', headers=admin_auth_headers)
    assert response.status_code == 200 and len(response.json) == 2
    assert all({'sdt', 'email', 'rfid_uid'} <= set(row) for row in response.json)


@pytest.mark.parametrize('headers_fixture,status', [('staff_auth_headers', 403), ('customer_auth_headers', 403)])
def test_non_desk_users_cannot_collect_cash(client, request, headers_fixture, status):
    assert client.post('/api/admin/invoices/1/record-payment', headers=request.getfixturevalue(headers_fixture),
                       json={'sotien': 100000}).status_code == status


@pytest.mark.parametrize('role', ['admin', 'manager', 'letan'])
def test_front_desk_can_collect_cash(app, client, admin_auth_headers, role):
    with app.app_context():
        db.session.get(NhanVien, app.config['TEST_ADMIN_ID']).role = role
        invoice = HoaDon(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_ADMIN_ID'], tongtien=100000)
        db.session.add(invoice); db.session.commit(); invoice_id = invoice.mahd
    assert client.post(f'/api/admin/invoices/{invoice_id}/record-payment', headers=admin_auth_headers,
                       json={'sotien': 100000, 'phuongthuc': 'Tiền mặt'}).status_code == 201


def test_customer_list_survives_before_rfid_migration(app, client, admin_auth_headers, caplog):
    with app.app_context():
        RFIDEnrollment.__table__.drop(db.engine)
        CustomerRFIDCard.__table__.drop(db.engine)
        app.config['IOT_DEVICE_KEYS'] = ''
    response = client.get('/api/admin/customers/list', headers=admin_auth_headers)
    assert response.status_code == 200 and response.json[0]['rfid_uid'] is None
    assert 'RFID schema not ready' in caplog.text
    # The absence check does not leave the request transaction failed.
    assert client.get('/api/admin/customers/list', headers=admin_auth_headers).status_code == 200


@pytest.fixture
def registered_packages(app, assigned_customers):
    with app.app_context():
        service = DichVu.query.filter_by(tendv='Own service').one()
        package = packages.save_package(dict(tengoi='Registered package', giagoi=100000,
            validity_months=3, items=[dict(madv=service.madv, total_sessions=5)]))
        records = []
        for appointment in assigned_customers:
            customer_id = db.session.get(LichHen, appointment).makh
            purchase = packages.create_purchase(package.magoi, customer_id, 'cash')
            _, record, _ = packages.confirm_purchase(purchase.id, purchase.amount, method='cash')
            records.append((record.mathe, customer_id))
        db.session.commit()
        return dict(own=records[0][0], other=records[1][0], other_customer=records[1][1], service=service.madv)


def test_technician_reads_assigned_customer_package_without_contact_or_gift(app, client, staff_auth_headers, registered_packages):
    data = registered_packages
    base = '/api/admin/packages/treatments'
    rows = client.get(base, headers=staff_auth_headers).json['treatments']
    assert [r['mathe'] for r in rows] == [data['own']]
    assert rows[0]['phone'] is None and rows[0]['items'][0]['tendv'] == 'Own service'
    own = client.get(f"{base}/{data['own']}", headers=staff_auth_headers)
    assert own.status_code == 200 and own.json['can_gift'] is False and own.json['services'] == []
    assert own.json['treatment']['phone'] is None
    assert own.json['treatment']['items'][0]['total_sessions'] == 5
    assert client.get(f"{base}/{data['other']}", headers=staff_auth_headers).status_code == 404
    for query in [dict(makh=data['other_customer']), dict(search='0900000002'), dict(search='%')]:
        assert client.get(base, query_string=query, headers=staff_auth_headers).json['treatments'] == []
    for record in [data['own'], data['other']]:
        assert client.post(f'{base}/{record}/gifts', headers=staff_auth_headers,
                           json=dict(madv=data['service'], quantity=1)).status_code == 403
    with app.app_context():
        with pytest.raises(AppointmentServiceError) as error:
            packages.gift_service(data['own'], dict(madv=data['service'], quantity=1),
                                  db.session.get(NhanVien, app.config['TEST_STAFF_ID']))
        assert error.value.status_code == 403


@pytest.mark.parametrize('role', ['admin', 'manager', 'letan'])
def test_front_desk_reads_and_gifts_customer_packages(app, client, admin_auth_headers, registered_packages, role):
    data = registered_packages
    with app.app_context():
        db.session.get(NhanVien, app.config['TEST_ADMIN_ID']).role = role
        db.session.commit()
    base = '/api/admin/packages/treatments'
    rows = client.get(base, headers=admin_auth_headers).json['treatments']
    assert len(rows) == 2 and all(row['phone'] for row in rows)
    assert len(client.get(base, query_string=dict(search='0900000002'), headers=admin_auth_headers).json['treatments']) == 1
    detail = client.get(f"{base}/{data['own']}", headers=admin_auth_headers)
    assert detail.status_code == 200 and detail.json['can_gift'] is True
    assert detail.json['treatment']['phone'] == '0900000002'
    headers = {**admin_auth_headers, 'Idempotency-Key': f'desk-package-gift-{role}'}
    body = dict(madv=data['service'], quantity=1)
    first = client.post(f"{base}/{data['own']}/gifts", headers=headers, json=body)
    again = client.post(f"{base}/{data['own']}/gifts", headers=headers, json=body)
    assert first.status_code == 201 and again.status_code == 200
    assert first.json['item_id'] == again.json['item_id']
