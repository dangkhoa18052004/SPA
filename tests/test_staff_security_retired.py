"""Retiring MFA leaves passwords, DB permissions and demo workflows intact."""
from sqlalchemy import inspect
from app.extensions import db


def test_security_routes_and_cli_remain_retired_even_with_old_config(app, client, admin_auth_headers):
    app.config['STAFF_SECURITY_ENABLED'] = True  # A stale .env must not revive it.
    assert client.get('/admin/security').status_code == 404
    assert client.get('/api/me/security', headers=admin_auth_headers).status_code == 404
    for action in ('enroll', 'confirm', 'verify', 'disable', 'recovery-codes', 'lock'):
        assert client.post('/api/me/security/' + action, headers=admin_auth_headers, json={}).status_code == 404
    assert 'staff-security' not in app.cli.commands
    features = client.get('/api/me/operations', headers=admin_auth_headers).json['features']
    assert 'staff_security' not in features
    with app.app_context():
        assert not {'staff_mfa', 'staff_recovery_code', 'staff_step_up', 'staff_security_audit'} & set(inspect(db.engine).get_table_names())


def test_admin_can_manage_positions_without_a_second_factor(client, admin_auth_headers, staff_auth_headers):
    denied = client.post('/api/admin/roles', json={'tencv': 'Forbidden', 'dongiagio': 1000}, headers=staff_auth_headers)
    assert denied.status_code in (401, 403)
    result = client.post('/api/admin/roles', json={'tencv': 'Demo position', 'dongiagio': 1000}, headers=admin_auth_headers)
    assert result.status_code == 201, result.json


def test_staff_management_still_requires_admin(app, client, admin_auth_headers, staff_auth_headers):
    with app.app_context():
        from app.models import NhanVien
        account = db.session.get(NhanVien, app.config['TEST_STAFF_ID'])
        before = (account.role, account.trangthai)
        staff_id = account.manv
    denied = client.put(f'/api/admin/staff/{staff_id}', data={'role': 'admin'}, headers=staff_auth_headers)
    assert denied.status_code == 403
    with app.app_context():
        assert (db.session.get(NhanVien, staff_id).role, db.session.get(NhanVien, staff_id).trangthai) == before
    allowed = client.put(f'/api/admin/staff/{staff_id}', data={'hoten': 'Demo updated'}, headers=admin_auth_headers)
    assert allowed.status_code == 200, allowed.json


def test_login_password_change_and_logout_without_security_tables(app, client, admin_auth_headers):
    login = client.post('/api/auth/login/staff', json={'taikhoan': 'admin_test', 'matkhau': 'password'})
    assert login.status_code == 200 and login.json['access_token']
    changed = client.put('/api/profile/change-password', headers=admin_auth_headers,
                         json={'matkhau_cu': 'password', 'matkhau_moi': 'new-demo-password'})
    assert changed.status_code == 200, changed.json
    old = client.post('/api/auth/login/staff', json={'taikhoan': 'admin_test', 'matkhau': 'password'})
    assert old.status_code == 401
    assert client.post('/api/auth/login/staff', json={'taikhoan': 'admin_test', 'matkhau': 'new-demo-password'}).status_code == 200
    assert client.post('/api/auth/logout', headers=admin_auth_headers).status_code == 200
