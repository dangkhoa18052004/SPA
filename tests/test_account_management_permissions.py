"""Account changes require admin; password resets persist as hashes."""
import pytest
from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash

from app.extensions import db
from app.models import KhachHang, NhanVien


@pytest.fixture(params=['manager', 'staff', 'letan', 'customer'])
def non_admin_headers(request, app, customer_auth_headers):
    if request.param == 'customer':
        return customer_auth_headers
    with app.app_context():
        actor = db.session.get(NhanVien, app.config['TEST_STAFF2_ID'])
        actor.role = request.param
        db.session.commit()
        token = create_access_token(identity=f'staff:{actor.manv}')
    return {'Authorization': f'Bearer {token}'}


def test_non_admin_cannot_edit_or_change_customer_status(app, client, non_admin_headers):
    customer_id = app.config['TEST_CUSTOMER_ID']
    denied = client.put(f'/api/admin/customers/edit/{customer_id}', headers=non_admin_headers,
                        json={'hoten': 'Unauthorized', 'matkhau': 'changed-password', 'trangthai': 'blocked'})
    assert denied.status_code == 403
    for status in ('blocked', 'active', 'pending'):
        assert client.patch(f'/api/admin/customers/update-status/{customer_id}',
                            headers=non_admin_headers, json={'trangthai': status}).status_code == 403
    with app.app_context():
        customer = db.session.get(KhachHang, customer_id)
        assert customer.hoten == 'Khách hàng Test'
        assert customer.trangthai == 'active'
        assert check_password_hash(customer.matkhau, 'password')


def test_admin_can_edit_lock_and_unlock_customer(app, client, admin_auth_headers):
    customer_id = app.config['TEST_CUSTOMER_ID']
    result = client.put(f'/api/admin/customers/edit/{customer_id}', headers=admin_auth_headers,
                        json={'hoten': 'Updated customer'})
    assert result.status_code == 200, result.json
    for status in ('blocked', 'active'):
        result = client.patch(f'/api/admin/customers/update-status/{customer_id}',
                              headers=admin_auth_headers, json={'trangthai': status})
        assert result.status_code == 200, result.json
        with app.app_context():
            customer = db.session.get(KhachHang, customer_id)
            assert customer.hoten == 'Updated customer'
            assert customer.trangthai == status


def test_manager_can_still_view_and_add_customers(app, client):
    with app.app_context():
        actor = db.session.get(NhanVien, app.config['TEST_STAFF2_ID'])
        actor.role = 'manager'
        db.session.commit()
        headers = {'Authorization': f'Bearer {create_access_token(identity=f"staff:{actor.manv}")}'}
    assert client.get('/api/admin/customers/list', headers=headers).status_code == 200
    assert client.get(f'/api/admin/customers/detail/{app.config["TEST_CUSTOMER_ID"]}', headers=headers).status_code == 200
    result = client.post('/api/admin/customers/add', headers=headers,
                         json={'hoten': 'New customer', 'sdt': '0901234567', 'taikhoan': 'new-customer', 'matkhau': 'new-password-123'})
    assert result.status_code == 201, result.json


def test_non_admin_cannot_reset_staff_password(app, client, non_admin_headers):
    result = client.put(f'/api/admin/staff/{app.config["TEST_STAFF_ID"]}',
                        headers=non_admin_headers, data={'matkhau': 'unauthorized-password'})
    assert result.status_code == 403
    with app.app_context():
        assert check_password_hash(db.session.get(NhanVien, app.config['TEST_STAFF_ID']).matkhau, 'password')


def test_admin_resets_staff_password_and_login_uses_new_password(app, client, admin_auth_headers):
    staff_id = app.config['TEST_STAFF_ID']
    password = 'new-staff-password'
    result = client.put(f'/api/admin/staff/{staff_id}', headers=admin_auth_headers, data={'matkhau': password})
    assert result.status_code == 200, result.json
    assert 'matkhau' not in result.json
    with app.app_context():
        stored = db.session.get(NhanVien, staff_id).matkhau
        assert stored != password
        assert check_password_hash(stored, password)
    for candidate, expected in [('password', 401), (password, 200)]:
        login = client.post('/api/auth/login/staff', json={'taikhoan': 'staff_test', 'matkhau': candidate})
        assert login.status_code == expected, login.json


@pytest.mark.parametrize('data, expected', [
    ({'hoten': 'Updated name'}, 200),
    ({'matkhau': ''}, 200),
    ({'matkhau': 'short', 'hoten': 'Must not persist'}, 400),
])
def test_omitted_empty_or_short_password_keeps_existing_hash(app, client, admin_auth_headers, data, expected):
    staff_id = app.config['TEST_STAFF_ID']
    with app.app_context():
        staff = db.session.get(NhanVien, staff_id)
        before = (staff.matkhau, staff.hoten)
    result = client.put(f'/api/admin/staff/{staff_id}', headers=admin_auth_headers, data=data)
    assert result.status_code == expected, result.json
    with app.app_context():
        staff = db.session.get(NhanVien, staff_id)
        assert staff.matkhau == before[0]
        assert staff.hoten == (data.get('hoten', before[1]) if expected == 200 else before[1])
