"""Counter customers (no account) and online activation of an existing profile."""
import re
from datetime import time, timedelta

import pytest
from werkzeug.security import check_password_hash

from app.extensions import db
from app.models import (CaLam, CustomerAccountActivation, DichVu, HoaDon, KhachHang, LichHen,
                        nhanvien_calam)
from app.services import account_activation_service as activation
from app.time_utils import vn_now

PASSWORD = 'activated-password-123'


@pytest.fixture()
def mail(monkeypatch):
    sent = []
    def fake_send(to_email, subject, body, *args, **kwargs):
        sent.append(dict(to=to_email, subject=subject, body=body))
        return True
    monkeypatch.setattr('app.services.email_service.send_email', fake_send)
    monkeypatch.setattr('app.routes.auth_bp.send_email', fake_send)
    return sent


def last_otp(mail):
    return re.search(r'>(\d{6})<', mail[-1]['body']).group(1)


def counter_customer(client, headers, sdt='0912345678', hoten='Khách tại quầy'):
    response = client.post('/api/admin/customers/add-quick', headers=headers, json=dict(hoten=hoten, sdt=sdt))
    assert response.status_code in (200, 201), response.json
    return response.json['makh']


def start(client, sdt):
    """Register step 1 for a counter phone: opens the prefilled activation form."""
    response = client.post('/api/auth/register/check-phone', json={'sdt': sdt})
    assert response.status_code == 200 and response.json['status'] == 'activation_required', response.json
    return response.json


def details(client, token, email='new-owner@example.test', **extra):
    body = dict(activation_token=token, hoten='Tên Đã Sửa', email=email, matkhau=PASSWORD, confirm_matkhau=PASSWORD, **extra)
    return client.post('/api/auth/activation/details', json=body)


def check(client, sdt):
    response = client.post('/api/auth/register/check-phone', json={'sdt': sdt})
    assert response.status_code == 200
    return response.json['status']


# ---------- 1. Counter customers ----------

def test_counter_profile_without_account_and_no_duplicate(app, client, admin_auth_headers):
    makh = counter_customer(client, admin_auth_headers)
    again = client.post('/api/admin/customers/add-quick', headers=admin_auth_headers, json=dict(hoten='Khác', sdt='0912345678'))
    assert again.status_code == 200 and again.json['makh'] == makh
    with app.app_context():
        assert KhachHang.query.filter_by(sdt='0912345678').count() == 1
        customer = db.session.get(KhachHang, makh)
        assert customer.trangthai == 'offline' and customer.email is None
    login = client.post('/api/auth/login/customer', json=dict(taikhoan='0912345678', matkhau='0912345678'))
    assert login.status_code in (401, 403)


# ---------- 2. Three phone cases ----------

def test_check_phone_three_cases(app, client, admin_auth_headers):
    assert check(client, '0999888777') == 'new'
    counter_customer(client, admin_auth_headers)
    assert check(client, '0912345678') == 'activation_required'
    assert check(client, '0900000002') == 'account_exists'  # fixture customer, active
    prefill = client.post('/api/auth/register/check-phone', json={'sdt': '0912345678'}).json
    assert prefill['hoten'] == 'Khách tại quầy' and prefill['sdt'] == '0912345678' and prefill['activation_token']
    assert 'makh' not in prefill and 'email' not in prefill
    for sdt in ('0999888777', '0900000002'):  # no profile data or session for the other two cases
        body = client.post('/api/auth/register/check-phone', json={'sdt': sdt}).json
        assert 'hoten' not in body and 'activation_token' not in body
    assert client.post('/api/auth/register/check-phone', json={'sdt': '12ab'}).status_code == 400


def test_new_phone_still_uses_normal_registration(app, client, mail):
    assert check(client, '0977000111') == 'new'
    response = client.post('/api/auth/register', json=dict(taikhoan='brandnew', matkhau='brand-new-password', hoten='Mới',
        email='brandnew@example.test', sdt='0977000111'))
    assert response.status_code == 201
    otp = re.search(r'>(\d{6})<', mail[-1]['body']).group(1)
    assert client.post('/api/auth/verify-otp', json=dict(email='brandnew@example.test', otp_code=otp)).status_code == 200
    assert check(client, '0977000111') == 'account_exists'


def test_normal_register_refuses_counter_phone(app, client, admin_auth_headers):
    counter_customer(client, admin_auth_headers)
    response = client.post('/api/auth/register', json=dict(taikhoan='hijack', matkhau='hijack-password-1', hoten='X',
        email='hijack@example.test', sdt='0912345678'))
    assert response.status_code == 409 and response.json['code'] == 'activation_required'
    with app.app_context():
        assert KhachHang.query.filter_by(sdt='0912345678').one().trangthai == 'offline'


# ---------- 3-5. Full activation keeps the same record and history ----------

def test_activation_keeps_customer_id_history_and_locks_phone(app, client, admin_auth_headers, mail):
    makh = counter_customer(client, admin_auth_headers)
    with app.app_context():
        day = vn_now().date() + timedelta(days=2)
        shift = CaLam(ngay=day, giobatdau=time(8), gioketthuc=time(18), sogio=10)
        service = DichVu(tendv='Counter service', gia=100000, thoiluong=30, active=True)
        db.session.add_all([shift, service]); db.session.flush()
        db.session.execute(nhanvien_calam.insert().values(manv=app.config['TEST_STAFF_ID'], maca=shift.maca))
        db.session.add(HoaDon(makh=makh, manv=app.config['TEST_STAFF_ID'], tongtien=100000))
        db.session.commit()
        service_id = service.madv
    booking = client.post('/api/admin/appointments', headers=admin_auth_headers, json=dict(makh=makh,
        madv_list=[service_id], ngaygio=f'{day}T09:00', manv=app.config['TEST_STAFF_ID']))
    assert booking.status_code == 201, booking.json

    owner = start(client, '0912345678')
    assert owner['hoten'] == 'Khách tại quầy' and owner['sdt'] == '0912345678'
    token = owner['activation_token']
    with app.app_context():
        row = db.session.get(CustomerAccountActivation, makh)
        assert row.token_hash and token not in row.token_hash  # stored hashed

    # Phone cannot be changed through the API.
    changed = details(client, token, sdt='0999999999')
    assert changed.status_code == 400 and changed.json['code'] == 'phone_locked'
    sent = details(client, token, sdt='0912345678')
    assert sent.status_code == 200, sent.json
    assert mail[-1]['to'] == 'new-owner@example.test'
    with app.app_context():
        assert db.session.get(KhachHang, makh).trangthai == 'offline'  # not active before OTP
        row = db.session.get(CustomerAccountActivation, makh)
        assert last_otp(mail) not in row.otp_hash  # OTP stored hashed

    done = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=last_otp(mail)))
    assert done.status_code == 200, done.json
    with app.app_context():
        customer = db.session.get(KhachHang, makh)
        assert customer.trangthai == 'active' and customer.sdt == '0912345678'
        assert customer.hoten == 'Tên Đã Sửa' and customer.email == 'new-owner@example.test'
        assert check_password_hash(customer.matkhau, PASSWORD)
        assert KhachHang.query.filter_by(sdt='0912345678').count() == 1
        assert LichHen.query.filter_by(makh=makh).count() == 1
        assert HoaDon.query.filter_by(makh=makh).count() == 1
        row = db.session.get(CustomerAccountActivation, makh)
        assert row.completed_at and row.token_hash is None and row.pending_password_hash is None
    login = client.post('/api/auth/login/customer', json=dict(taikhoan='0912345678', matkhau=PASSWORD))
    assert login.status_code == 200 and login.json['user']['makh'] == makh
    assert check(client, '0912345678') == 'account_exists'
    # Token cannot be replayed.
    replay = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code='000000'))
    assert replay.status_code == 401


# ---------- 4. OTP failures ----------

def activated_session(client, headers, mail, sdt='0912345678', email='new-owner@example.test'):
    makh = counter_customer(client, headers, sdt=sdt)
    token = start(client, sdt)['activation_token']
    assert details(client, token, email=email).status_code == 200
    return makh, token


def test_wrong_otp_is_limited(app, client, admin_auth_headers, mail):
    makh, token = activated_session(client, admin_auth_headers, mail)
    good = last_otp(mail)
    wrong = '000000' if good != '000000' else '111111'
    for remaining in range(activation.OTP_MAX_ATTEMPTS - 1, -1, -1):
        response = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=wrong))
        assert response.status_code == 400 and response.json['remaining'] == remaining
    locked = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=good))
    assert locked.status_code == 429 and locked.json['code'] == 'otp_locked'
    with app.app_context():
        assert db.session.get(KhachHang, makh).trangthai == 'offline'


def test_expired_otp_and_resend(app, client, admin_auth_headers, mail):
    makh, token = activated_session(client, admin_auth_headers, mail)
    old = last_otp(mail)
    with app.app_context():
        row = db.session.get(CustomerAccountActivation, makh)
        row.otp_expires_at = vn_now() - timedelta(seconds=1)
        db.session.commit()
    expired = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=old))
    assert expired.status_code == 400 and expired.json['code'] == 'otp_expired'
    # Resend respects the cooldown, then issues a fresh code.
    cooldown = client.post('/api/auth/activation/resend-otp', json=dict(activation_token=token))
    assert cooldown.status_code == 429 and cooldown.headers.get('Retry-After')
    with app.app_context():
        row = db.session.get(CustomerAccountActivation, makh)
        row.otp_sent_at = vn_now() - timedelta(minutes=2)
        db.session.commit()
    assert client.post('/api/auth/activation/resend-otp', json=dict(activation_token=token)).status_code == 200
    fresh = last_otp(mail)
    assert client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=fresh)).status_code == 200


def test_resend_has_send_limit(app, client, admin_auth_headers, mail):
    makh, token = activated_session(client, admin_auth_headers, mail)
    statuses = []
    for _ in range(activation.OTP_MAX_SENDS + 1):
        with app.app_context():
            row = db.session.get(CustomerAccountActivation, makh)
            row.otp_sent_at = vn_now() - timedelta(minutes=2)
            db.session.commit()
        statuses.append(client.post('/api/auth/activation/resend-otp', json=dict(activation_token=token)).status_code)
    assert statuses[:activation.OTP_MAX_SENDS - 1] == [200] * (activation.OTP_MAX_SENDS - 1)
    assert statuses[-1] == 429


def test_activation_requires_session_from_phone_check(app, client, admin_auth_headers, mail):
    counter_customer(client, admin_auth_headers)
    # Without the token from step 1 the form and OTP steps cannot run.
    assert details(client, 'x' * 43).status_code == 401
    assert client.post('/api/auth/activation/verify-otp', json=dict(activation_token='x' * 43, otp_code='123456')).status_code == 401
    # A token for one profile never changes another profile.
    other = counter_customer(client, admin_auth_headers, sdt='0912000000', hoten='Other')
    token = start(client, '0912000000')['activation_token']
    changed = details(client, token, sdt='0912345678')
    assert changed.status_code == 400 and changed.json['code'] == 'phone_locked'
    with app.app_context():
        assert KhachHang.query.filter_by(sdt='0912345678').one().trangthai == 'offline'
        assert db.session.get(KhachHang, other).trangthai == 'offline'
    assert mail == []


def test_checking_phone_again_replaces_previous_session(app, client, admin_auth_headers, mail):
    makh, token = activated_session(client, admin_auth_headers, mail)
    start(client, '0912345678')
    response = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=last_otp(mail)))
    assert response.status_code == 401


def test_expired_session_is_rejected(app, client, admin_auth_headers, mail):
    makh = counter_customer(client, admin_auth_headers)
    token = start(client, '0912345678')['activation_token']
    with app.app_context():
        db.session.get(CustomerAccountActivation, makh).token_expires_at = vn_now() - timedelta(seconds=1)
        db.session.commit()
    assert details(client, token).status_code == 401


# ---------- Email validation ----------

def test_duplicate_or_invalid_email_is_rejected(app, client, admin_auth_headers, mail):
    makh = counter_customer(client, admin_auth_headers)
    token = start(client, '0912345678')['activation_token']
    taken = details(client, token, email='CUSTOMER@example.com')  # fixture customer's email, other case
    assert taken.status_code == 409 and taken.json['code'] == 'email_taken'
    assert details(client, token, email='not-an-email').status_code == 400
    mismatch = client.post('/api/auth/activation/details', json=dict(activation_token=token, hoten='A', email='ok@example.test',
        matkhau=PASSWORD, confirm_matkhau=PASSWORD + 'x'))
    assert mismatch.status_code == 400 and mismatch.json['code'] == 'password_mismatch'
    assert client.post('/api/auth/activation/details', json=dict(activation_token=token, hoten='A', email='ok@example.test',
        matkhau='short', confirm_matkhau='short')).status_code == 400
    assert mail == []


def test_email_taken_between_form_and_otp(app, client, admin_auth_headers, mail):
    makh, token = activated_session(client, admin_auth_headers, mail, email='race@example.test')
    otp = last_otp(mail)
    with app.app_context():
        db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID']).email = 'race@example.test'
        db.session.commit()
    response = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=otp))
    assert response.status_code == 409 and response.json['code'] == 'email_taken'
    with app.app_context():
        assert db.session.get(KhachHang, makh).trangthai == 'offline'


def test_profile_locked_mid_flow_cannot_be_activated(app, client, admin_auth_headers, mail):
    makh, token = activated_session(client, admin_auth_headers, mail)
    otp = last_otp(mail)
    with app.app_context():
        db.session.get(KhachHang, makh).trangthai = 'offline_blocked'  # staff locked it meanwhile
        db.session.commit()
    assert client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=otp)).status_code == 401
    with app.app_context():
        row = db.session.get(CustomerAccountActivation, makh)
        assert row.completed_at is None and db.session.get(KhachHang, makh).trangthai == 'offline_blocked'
    assert check(client, '0912345678') == 'contact_spa'


def test_activation_endpoints_are_rate_limited(app, client):
    app.config['AUTH_RATE_LIMIT_ENABLED'] = True
    statuses = [client.post('/api/auth/register/check-phone', json={'sdt': '0911222333'}).status_code for _ in range(11)]
    assert statuses[:10] == [200] * 10 and statuses[10] == 429


# ---------- Welcome voucher for walk-in customers opening an account ----------

from test_loyalty_voucher_issuance import configure, gift_template  # noqa: E402,F401  (fixture reuse)
from app.models import CustomerOtpRegistration, LoyaltyReward, LoyaltyRewardRedemption  # noqa: E402


def old_counter_profile(app, sdt='0912345678'):
    """A walk-in profile created before the welcome programme started."""
    with app.app_context():
        customer = KhachHang(hoten='Khách cũ tại quầy', sdt=sdt, taikhoan=sdt, matkhau='unusable', trangthai='offline',
                             ngaytao=vn_now() - timedelta(days=30))
        db.session.add(customer); db.session.commit()
        return customer.makh


def open_account(client, mail, sdt='0912345678', email='walkin@example.test'):
    token = start(client, sdt)['activation_token']
    assert details(client, token, email=email).status_code == 200
    return token, client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=last_otp(mail)))


def test_walk_in_opening_account_gets_welcome_voucher_once(app, client, gift_template, mail):
    configure(app, gift_template)
    makh = old_counter_profile(app)
    token, response = open_account(client, mail)
    assert response.status_code == 200, response.json
    assert response.json['welcome_voucher']['issued'] is True
    with app.app_context():
        marker = db.session.get(CustomerOtpRegistration, makh)
        assert marker and marker.registered_at >= vn_now() - timedelta(minutes=5)  # activation time, not profile age
        row = LoyaltyRewardRedemption.query.filter_by(makh=makh).one()
        assert row.welcome_once_key == f'welcome:{makh}' and row.points_spent == 0
        assert db.session.get(LoyaltyReward, gift_template).stock == 4
    # A replayed activation cannot issue a second voucher.
    assert client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code='000000')).status_code == 401
    with app.app_context():
        assert LoyaltyRewardRedemption.query.filter_by(makh=makh).count() == 1


def test_walk_in_activation_outside_programme_still_activates(app, client, gift_template, mail):
    configure(app, gift_template, enabled=False)
    makh = old_counter_profile(app)
    _, response = open_account(client, mail)
    assert response.status_code == 200 and response.json['welcome_voucher'] == dict(issued=False, reason='disabled')
    with app.app_context():
        assert db.session.get(KhachHang, makh).trangthai == 'active'
        assert LoyaltyRewardRedemption.query.count() == 0


def test_old_self_registered_pending_is_still_not_new(app, client, gift_template):
    # The counter exception must not widen the rule for ordinary old registrations.
    from app.services import voucher_issuance_service as issuance
    configure(app, gift_template)
    with app.app_context():
        customer = KhachHang(hoten='Cũ', taikhoan='old_pending', matkhau='x', trangthai='active', ngaytao=vn_now() - timedelta(days=30))
        db.session.add(customer); db.session.flush()
        db.session.add(CustomerOtpRegistration(makh=customer.makh, registered_at=vn_now()))
        db.session.flush()
        assert issuance.issue_welcome(customer) == dict(issued=False, reason='not_new_registration')
        db.session.rollback()


def test_welcome_error_rolls_back_walk_in_activation(app, client, gift_template, mail, monkeypatch):
    configure(app, gift_template)
    makh = old_counter_profile(app)
    from app.services import loyalty_service
    def fail(*args, **kwargs):
        raise RuntimeError('database unavailable')
    monkeypatch.setattr(loyalty_service, 'issue_reward', fail)
    token = start(client, '0912345678')['activation_token']
    assert details(client, token, email='walkin@example.test').status_code == 200
    otp = last_otp(mail)
    failed = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=otp))
    assert failed.status_code == 500 and failed.json['code'] == 'activation_failed'
    with app.app_context():
        assert db.session.get(KhachHang, makh).trangthai == 'offline'
        assert db.session.get(CustomerOtpRegistration, makh) is None
        assert db.session.get(CustomerAccountActivation, makh).completed_at is None
        assert db.session.get(LoyaltyReward, gift_template).stock == 5
    monkeypatch.undo()
    monkeypatch.setattr('app.services.email_service.send_email', lambda *a, **k: True)
    retried = client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=otp))
    assert retried.status_code == 200 and retried.json['welcome_voucher']['issued'] is True
