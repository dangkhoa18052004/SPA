"""Regression cases from KE_HOACH_SUA_LOI_TOAN_DIEN; synthetic accounts only."""
from datetime import timedelta

import pytest
import json
from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import KhachHang, NhanVien
from app.time_utils import vn_now


def test_staff_cannot_read_customer_appointments(client, staff_auth_headers):
    assert client.get('/api/appointments/my-appointments', headers=staff_auth_headers).status_code == 403


@pytest.mark.parametrize('path', ['/api/auth/profile', '/api/profile', '/api/appointments/my-appointments'])
def test_disabled_staff_token_is_rejected(app, client, staff_auth_headers, path):
    with app.app_context():
        db.session.get(NhanVien, app.config['TEST_STAFF_ID']).trangthai = False
        db.session.commit()
    assert client.get(path, headers=staff_auth_headers).status_code in (401, 403)


@pytest.mark.parametrize('status', ['pending', 'blocked', 'offline'])
def test_inactive_customer_token_is_rejected(app, client, customer_auth_headers, status):
    with app.app_context():
        db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID']).trangthai = status
        db.session.commit()
    assert client.get('/api/profile', headers=customer_auth_headers).status_code in (401, 403)


@pytest.mark.parametrize('identity', ['staff:nope', 'staff:-1', 'alien:1', '1', 'customer:1:2'])
def test_invalid_identity_does_not_crash(app, client, identity):
    with app.app_context():
        token = create_access_token(identity=identity)
    response = client.get('/api/profile', headers={'Authorization': f'Bearer {token}'})
    assert response.status_code == 401


@pytest.mark.parametrize('version', [None, True, 0, -1, '1'])
def test_legacy_cookie_is_cleared_before_account_lookup(client, monkeypatch, version):
    def unexpected_lookup(*args, **kwargs):
        raise AssertionError('An unversioned or malformed cookie must not query account tables')
    monkeypatch.setattr('app.decorators.resolve_active_identity', unexpected_lookup)
    with client.session_transaction() as cookie:
        cookie.update(user_type='customer', user_id=1)
        if version is not None:
            cookie['auth_version'] = version
    assert client.get('/').status_code == 200
    with client.session_transaction() as cookie:
        assert 'user_type' not in cookie and 'user_id' not in cookie
    assert client.post('/api/auth/restore-session').status_code == 401


@pytest.mark.parametrize('payload', [None, [], [1], True, 42, 'hello', {'taikhoan': 123, 'matkhau': {}}])
def test_auth_bad_input_is_json_400(client, payload):
    response = client.post('/api/auth/login/customer', data=json.dumps(payload), content_type='application/json')
    assert response.status_code == 400
    assert response.is_json


def test_api_framework_errors_are_json(client):
    for path, method, status in [('/api', 'get', 404), ('/api/missing', 'get', 404), ('/api/auth/login/customer', 'put', 405)]:
        response = getattr(client, method)(path)
        assert response.status_code == status
        assert response.is_json
        assert response.json['success'] is False
        assert response.json['request_id'] == response.headers['X-Request-ID']


def test_empty_get_with_json_header_still_works(client, customer_auth_headers):
    response = client.get('/api/profile', headers={**customer_auth_headers, 'Content-Type': 'application/json'})
    assert response.status_code == 200


def test_quick_customer_has_no_phone_password(app, client, admin_auth_headers):
    response = client.post('/api/admin/customers/add-quick', headers=admin_auth_headers,
                           json={'hoten': 'Walk in', 'sdt': '0901111222'})
    assert response.status_code == 201
    with app.app_context():
        customer = db.session.get(KhachHang, response.json['makh'])
        assert not check_password_hash(customer.matkhau, '0901111222')
        assert customer.trangthai == 'offline'
    login = client.post('/api/auth/login/customer', json={'taikhoan': '0901111222', 'matkhau': '0901111222'})
    assert login.status_code in (401, 403)


def test_quick_customer_can_book_at_counter_and_activation_requires_verification(app, client, admin_auth_headers):
    from datetime import time
    from app.models import DichVu, CaLam, nhanvien_calam
    created = client.post('/api/admin/customers/add-quick', headers=admin_auth_headers,
        json=dict(hoten='Counter customer', sdt='0901111333'))
    customer_id = created.json['makh']
    with app.app_context():
        day = vn_now().date() + timedelta(days=3)
        shift = CaLam(ngay=day, giobatdau=time(8), gioketthuc=time(18), sogio=10)
        service = DichVu(tendv='Counter test service', gia=100000, thoiluong=30, active=True)
        db.session.add_all([shift, service])
        db.session.flush()
        db.session.execute(nhanvien_calam.insert().values(manv=app.config['TEST_STAFF_ID'], maca=shift.maca))
        db.session.commit()
        service_id = service.madv
    assert client.get(f'/api/admin/service-prices?makh={customer_id}', headers=admin_auth_headers).status_code == 200
    booking = client.post('/api/admin/appointments', headers=admin_auth_headers, json=dict(makh=customer_id,
        madv_list=[service_id], ngaygio=f'{day}T09:00', manv=app.config['TEST_STAFF_ID']))
    assert booking.status_code == 201, booking.json
    status_url = f'/api/admin/customers/update-status/{customer_id}'
    assert client.patch(status_url, headers=admin_auth_headers, json={'trangthai':'blocked'}).status_code == 200
    assert client.patch(status_url, headers=admin_auth_headers, json={'trangthai':'active'}).status_code == 409
    assert client.patch(status_url, headers=admin_auth_headers, json={'trangthai':'offline'}).status_code == 200
    edit_url = f'/api/admin/customers/edit/{customer_id}'
    assert client.put(edit_url, headers=admin_auth_headers, json={'trangthai':'active'}).status_code == 409
    activated = client.put(edit_url, headers=admin_auth_headers, json=dict(trangthai='active', ownership_verified=True, matkhau='verified-password-123'))
    assert activated.status_code == 200
    assert client.post('/api/auth/login/customer', json=dict(taikhoan='0901111333', matkhau='verified-password-123')).status_code == 200


def test_registration_cannot_overwrite_pending_owner(app, client):
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        customer.trangthai = 'pending'
        db.session.commit()
    response = client.post('/api/auth/register', json=dict(taikhoan='attacker', matkhau='new-password-123',
        hoten='Attacker', email='attacker@example.test', sdt='0900000002'))
    assert response.status_code == 409
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        assert customer.email == 'customer@example.com'
        assert check_password_hash(customer.matkhau, 'password')


def test_legacy_default_password_is_blocked_before_backfill_and_cannot_claim_contact_email(app, client, monkeypatch):
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        customer.matkhau = generate_password_hash(customer.sdt)
        db.session.commit()
    monkeypatch.setattr('app.routes.auth_bp.send_email', lambda *args, **kwargs: pytest.fail('Unverified legacy contact cannot receive an ownership challenge'))
    login = client.post('/api/auth/login/customer', json=dict(taikhoan='customer_test', matkhau='0900000002'))
    assert login.status_code == 403 and 'access_token' not in login.json
    assert client.post('/api/auth/forgot-password', json=dict(identifier='customer@example.com')).status_code == 200
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        assert customer.resettoken is None and customer.trangthai == 'active'
        customer.resettoken = '123456'  # Challenge issued by the old application before the cutover.
        customer.resettokenexpire = vn_now() + timedelta(minutes=10)
        db.session.commit()
    assert client.post('/api/auth/reset-password', json=dict(identifier='customer@example.com',reset_code='123456',matkhau='attacker-password-123')).status_code == 400


def test_reset_requires_target_and_does_not_consume_other_account(app, client):
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        customer.resettoken = '123456'
        customer.resettokenexpire = vn_now() + timedelta(minutes=10)
        other = KhachHang(hoten='Other', taikhoan='other', email='other@example.test', trangthai='active',
            matkhau=generate_password_hash('old-password'), resettoken='123456', resettokenexpire=customer.resettokenexpire)
        db.session.add(other)
        db.session.commit()
        other_id = other.makh
    payload = dict(reset_code='123456', matkhau='new-password-123')
    assert client.post('/api/auth/reset-password', json=payload).status_code == 400
    response = client.post('/api/auth/reset-password', json={**payload, 'identifier': 'other@example.test'})
    assert response.status_code == 200
    assert client.post('/api/auth/reset-password', json={**payload, 'identifier': 'other@example.test'}).status_code == 400
    with app.app_context():
        assert check_password_hash(db.session.get(KhachHang, other_id).matkhau, 'new-password-123')
        assert check_password_hash(db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID']).matkhau, 'password')


def test_login_preserves_password_spaces(app, client):
    password = '  a passphrase  '
    with app.app_context():
        db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID']).matkhau = generate_password_hash(password)
        db.session.commit()
    assert client.post('/api/auth/login/customer', json={'taikhoan': 'customer_test', 'matkhau': password}).status_code == 200


def test_reset_revokes_jwt_and_copied_cookie(app, client, customer_auth_headers):
    logged = client.post('/api/auth/login/customer', json={'taikhoan': 'customer_test', 'matkhau': 'password'})
    token = logged.json['access_token']
    cookie = client.get_cookie('session').value
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        customer.resettoken = '123456'
        customer.resettokenexpire = vn_now() + timedelta(minutes=10)
        db.session.commit()
    assert client.post('/api/auth/reset-password', json=dict(identifier='customer@example.com', reset_code='123456', matkhau='new-password-123')).status_code == 200
    for headers in (customer_auth_headers, {'Authorization': f'Bearer {token}'}):
        assert client.get('/api/profile', headers=headers).status_code == 401
    copied = app.test_client()
    copied.set_cookie('session', cookie)
    assert copied.post('/api/auth/restore-session').status_code == 401
    fresh = client.post('/api/auth/login/customer', json={'taikhoan': 'customer_test', 'matkhau': 'new-password-123'})
    assert client.get('/api/profile', headers={'Authorization': f"Bearer {fresh.json['access_token']}"}).status_code == 200


def test_block_unblock_does_not_revive_old_token(app, client, customer_auth_headers, admin_auth_headers):
    url = f"/api/admin/customers/update-status/{app.config['TEST_CUSTOMER_ID']}"
    assert client.patch(url, headers=admin_auth_headers, json={'trangthai': 'blocked'}).status_code == 200
    assert client.patch(url, headers=admin_auth_headers, json={'trangthai': 'active'}).status_code == 200
    assert client.get('/api/profile', headers=customer_auth_headers).status_code == 401
    assert client.get('/api/profile', headers=admin_auth_headers).status_code == 200


def test_versionless_token_is_rejected(app, client):
    with app.app_context():
        token = create_access_token(identity=f"customer:{app.config['TEST_CUSTOMER_ID']}", additional_claims={'auth_version': None})
    assert client.get('/api/profile', headers={'Authorization': f'Bearer {token}'}).status_code == 401


def test_password_change_rollback_does_not_revoke(app, client, customer_auth_headers):
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        customer.matkhau = generate_password_hash('changed-password')
        db.session.flush()
        db.session.rollback()
        assert customer.auth_version == 1
        assert check_password_hash(customer.matkhau, 'password')
    assert client.get('/api/profile', headers=customer_auth_headers).status_code == 200


def test_password_change_invalidates_outstanding_recovery_code(app, client, customer_auth_headers):
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        customer.resettoken = '123456'
        customer.resettokenexpire = vn_now() + timedelta(minutes=10)
        db.session.commit()
    changed = client.put('/api/profile/change-password', headers=customer_auth_headers,
        json=dict(matkhau_cu='password', matkhau_moi='changed-password-123'))
    assert changed.status_code == 200
    assert client.post('/api/auth/reset-password', json=dict(identifier='customer@example.com', reset_code='123456', matkhau='other-password-123')).status_code == 400
    with app.app_context():
        customer = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        assert customer.auth_version == 2 and customer.resettoken is None
        assert check_password_hash(customer.matkhau, 'changed-password-123')


def test_otp_collision_is_bound_to_email_and_used_once(app, client):
    with app.app_context():
        users = [KhachHang(hoten='OTP test', taikhoan=f'otp-{index}', email=f'otp-{index}@example.test',
            matkhau='hash', trangthai='pending', otp_code='123456', otp_expire=vn_now() + timedelta(minutes=10)) for index in range(2)]
        db.session.add_all(users)
        db.session.commit()
        ids = [user.makh for user in users]
    assert client.post('/api/auth/verify-otp', json={'otp_code': '123456'}).status_code == 400
    body = dict(otp_code='123456', email='otp-1@example.test')
    assert client.post('/api/auth/verify-otp', json=body).status_code == 200
    assert client.post('/api/auth/verify-otp', json=body).status_code == 404
    with app.app_context():
        assert db.session.get(KhachHang, ids[0]).trangthai == 'pending'
        assert db.session.get(KhachHang, ids[0]).otp_code == '123456'


@pytest.mark.parametrize('expiry', [None, -1, 0])
def test_reset_missing_or_expired_deadline_is_rejected(app, client, monkeypatch, expiry):
    now = vn_now()
    monkeypatch.setattr('app.routes.auth_bp.vn_now', lambda: now)
    with app.app_context():
        user = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        user.resettoken = '123456'
        user.resettokenexpire = now + timedelta(seconds=expiry) if expiry is not None else None
        db.session.commit()
    assert client.post('/api/auth/reset-password', json=dict(identifier='customer@example.com', reset_code='123456', matkhau='new-password-123')).status_code == 400


def test_default_password_dry_run_apply_and_retry(app):
    with app.app_context():
        user = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        user.matkhau = generate_password_hash(user.sdt)
        db.session.commit()
        original, version = user.matkhau, user.auth_version
    runner = app.test_cli_runner()
    dry = runner.invoke(args=['retire-default-passwords'])
    assert dry.exit_code == 0 and 'mode=dry-run' in dry.output and 'matched=1' in dry.output
    assert '0900000002' not in dry.output
    with app.app_context():
        assert db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID']).matkhau == original
    assert runner.invoke(args=['retire-default-passwords', '--apply']).exit_code != 0
    result = runner.invoke(args=['retire-default-passwords', '--apply', '--customer-id', str(app.config['TEST_CUSTOMER_ID'])])
    assert result.exit_code == 0 and 'matched=1' in result.output
    with app.app_context():
        user = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID'])
        assert user.trangthai == 'offline' and user.auth_version > version
        changed_hash = user.matkhau
    retry = runner.invoke(args=['retire-default-passwords', '--apply', '--customer-id', str(app.config['TEST_CUSTOMER_ID'])])
    assert retry.exit_code == 0 and 'matched=0' in retry.output
    with app.app_context():
        assert db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID']).matkhau == changed_hash


def test_auth_limit_survives_ip_changes_and_rollbacks(app, client):
    app.config['AUTH_RATE_LIMIT_ENABLED'] = True
    for index in range(31):
        response = client.post('/api/auth/login/customer', json=dict(taikhoan='customer_test', matkhau='wrong'),
            environ_overrides={'REMOTE_ADDR': f'127.0.1.{index + 1}'})
    assert response.status_code == 429
    assert int(response.headers['Retry-After']) > 0
    assert 'customer_test' not in response.get_data(as_text=True)


def test_api_500_does_not_expose_exception(app, client, caplog):
    @app.route('/api/test-remediation-failure')
    def broken():
        raise RuntimeError('private-password-code-token')
    response = client.get('/api/test-remediation-failure')
    assert response.status_code == 500 and response.is_json
    assert 'private-password-code-token' not in response.get_data(as_text=True) + caplog.text


def test_admin_bootstrap_does_not_overwrite_existing_credentials(app, monkeypatch, capsys):
    import create_admin as bootstrap
    monkeypatch.setattr(bootstrap, 'create_app', lambda: app)
    monkeypatch.setenv('ADMIN_INITIAL_USERNAME', 'bootstrap-test')
    monkeypatch.setenv('ADMIN_INITIAL_PASSWORD', 'bootstrap-password-123')
    bootstrap.create_admin()
    with app.app_context():
        user = NhanVien.query.filter_by(taikhoan='bootstrap-test').one()
        original = user.matkhau
    monkeypatch.setenv('ADMIN_INITIAL_PASSWORD', 'different-password-123')
    bootstrap.create_admin()
    with app.app_context():
        user = NhanVien.query.filter_by(taikhoan='bootstrap-test').one()
        assert user.matkhau == original and user.auth_version == 1
        assert check_password_hash(user.matkhau, 'bootstrap-password-123')
    output = capsys.readouterr().out
    assert 'bootstrap-password-123' not in output and 'different-password-123' not in output
