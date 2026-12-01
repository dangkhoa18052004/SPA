"""Real concurrent connections for sign-up and counter-profile activation."""
import re

import pytest
from test_loyalty_concurrency import concurrent_app, race  # noqa: F401  (fixture reuse)

from app.extensions import db
from app.models import CustomerAccountActivation, KhachHang

PASSWORD = 'activated-password-123'


@pytest.fixture()
def mail(monkeypatch):
    sent = []
    def fake_send(to_email, subject, body, *args, **kwargs):
        sent.append((to_email, body))
        return True
    monkeypatch.setattr('app.services.email_service.send_email', fake_send)
    monkeypatch.setattr('app.routes.auth_bp.send_email', fake_send)
    return sent


def otp_for(mail, email):
    return re.search(r'>(\d{6})<', [body for to, body in mail if to == email][-1]).group(1)


def ready_session(app, mail, sdt, email):
    """Counter profile -> phone check (prefill + token) -> details submitted."""
    with app.app_context():
        customer = KhachHang(hoten='Counter ' + sdt, sdt=sdt, taikhoan=sdt, matkhau='unusable', trangthai='offline')
        db.session.add(customer); db.session.commit()
        makh = customer.makh
    with app.test_client() as client:
        token = client.post('/api/auth/register/check-phone', json=dict(sdt=sdt)).json['activation_token']
        assert client.post('/api/auth/activation/details', json=dict(activation_token=token, hoten='Owner', email=email,
            matkhau=PASSWORD, confirm_matkhau=PASSWORD)).status_code == 200
    return makh, token, otp_for(mail, email)


def complete(app, token, otp):
    with app.test_client() as client:
        return client.post('/api/auth/activation/verify-otp', json=dict(activation_token=token, otp_code=otp)).status_code


def test_same_activation_submitted_twice_activates_once(concurrent_app, mail):
    app = concurrent_app
    makh, token, otp = ready_session(app, mail, '0912000001', 'once@example.test')
    statuses = sorted(race(lambda _: complete(app, token, otp), [1, 2]))
    assert statuses[0] == 200 and statuses[1] in (401, 409)
    with app.app_context():
        customer = db.session.get(KhachHang, makh)
        assert customer.trangthai == 'active' and customer.auth_version == 2
        assert db.session.get(CustomerAccountActivation, makh).completed_at is not None


def test_two_profiles_racing_for_one_email(concurrent_app, mail):
    app = concurrent_app
    first = ready_session(app, mail, '0912000002', 'shared@example.test')
    second = ready_session(app, mail, '0912000003', 'shared@example.test')
    statuses = sorted(race(lambda session: complete(app, session[1], session[2]), [first, second]))
    assert statuses == [200, 409]
    with app.app_context():
        assert KhachHang.query.filter_by(email='shared@example.test').count() == 1
        states = sorted(db.session.get(KhachHang, makh).trangthai for makh in (first[0], second[0]))
        assert states == ['active', 'offline']


def test_concurrent_registrations_for_one_phone_create_one_customer(concurrent_app, mail):
    app = concurrent_app
    def register(n):
        with app.test_client() as client:
            return client.post('/api/auth/register', json=dict(taikhoan=f'racer{n}', matkhau='racer-password-123', hoten='Racer',
                email=f'racer{n}@example.test', sdt='0912000004')).status_code
    assert sorted(race(register, [1, 2])) == [201, 409]
    with app.app_context():
        assert KhachHang.query.filter_by(sdt='0912000004').count() == 1


def test_counter_quick_add_and_online_register_race(concurrent_app, mail):
    app = concurrent_app
    def act(kind):
        with app.test_client() as client:
            if kind == 'counter':
                return client.post('/api/admin/customers/add-quick', headers=app.config['RACE_HEADERS'],
                                   json=dict(hoten='Walk in', sdt='0912000005')).status_code
            return client.post('/api/auth/register', json=dict(taikhoan='online5', matkhau='online-password-123', hoten='Online',
                email='online5@example.test', sdt='0912000005')).status_code
    results = dict(zip(['counter', 'online'], race(act, ['counter', 'online'])))
    # Whoever wins, the phone maps to exactly one customer and the loser is told so.
    assert results['counter'] in (200, 201) and results['online'] in (201, 409)
    with app.app_context():
        assert KhachHang.query.filter_by(sdt='0912000005').count() == 1


def test_double_submit_issues_one_welcome_voucher(concurrent_app, mail):
    from datetime import timedelta
    from app.models import LoyaltyRewardRedemption
    from app.services import loyalty_service as loyalty, voucher_issuance_service as issuance
    from app.time_utils import vn_iso, vn_now
    app = concurrent_app
    with app.app_context():
        reward = loyalty.save_reward(dict(name='Welcome', reward_type='voucher_amount', points_cost=0, reward_value=50000,
            allow_points_redemption=False, stock=5, validity_days=30))
        db.session.flush()
        issuance.update_welcome_config(dict(enabled=True, reward_id=reward.id, starts_at=vn_iso(vn_now() - timedelta(minutes=1)),
            ends_at=None), None)
        db.session.commit()
    makh, token, otp = ready_session(app, mail, '0912000009', 'welcome-race@example.test')
    statuses = sorted(race(lambda _: complete(app, token, otp), [1, 2]))
    assert statuses[0] == 200 and statuses[1] in (401, 409)
    with app.app_context():
        assert LoyaltyRewardRedemption.query.filter_by(makh=makh).count() == 1
