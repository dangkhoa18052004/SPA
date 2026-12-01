"""RFID check-in (ESP32 + RC522): device auth, UID normalization, check-in rules, idempotency, card management."""
from app.time_utils import vn_now
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

import pytest
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import AppointmentStatus, ChucVu, CustomerRFIDCard, KhachHang, LichHen, NhanVien, RFIDEnrollment
from app.services import rfid_service
from app.services.rfid_service import RFIDError, normalize_uid

DEVICE = 'BINSPA_FRONTDESK_01'
KEY = 'test-device-key-0123456789abcdef'
TEST_UID = 'FB:6E:4E:06'
NOW = datetime(2026, 11, 4, 10, 0, 0)


@pytest.fixture()
def rfid_app(app, monkeypatch):
    app.config.update(IOT_DEVICE_KEYS=f'{DEVICE}={KEY},BINSPA_SPARE=another-device-key-0123456789',
                      RFID_CHECKIN_BEFORE_MINUTES=30, RFID_CHECKIN_AFTER_MINUTES=30)
    monkeypatch.setattr(rfid_service, 'vn_now', lambda: NOW)
    return app


def headers(key=KEY):
    return {'X-Device-Key': key} if key is not None else {}


def scan(client, uid=TEST_UID, key=KEY, device=DEVICE):
    return client.post('/api/iot/checkin', json={'uid': uid, 'device_id': device}, headers=headers(key))


def add_card(app, uid=TEST_UID, makh=None, status='active'):
    with app.app_context():
        card = CustomerRFIDCard(makh=makh or app.config['TEST_CUSTOMER_ID'], uid=uid, status=status)
        db.session.add(card)
        db.session.commit()
        return card.id


def add_appointment(app, at, status=AppointmentStatus.CONFIRMED, makh=None):
    with app.app_context():
        apt = LichHen(makh=makh or app.config['TEST_CUSTOMER_ID'], ngaygio=at, trangthai=status,
                      manv=app.config['TEST_STAFF_ID'])
        db.session.add(apt)
        db.session.commit()
        return apt.malh


def appointment(app, malh):
    with app.app_context():
        apt = db.session.get(LichHen, malh)
        return apt.trangthai, apt.ghichu or ''


def add_customer(app, name='Khách khác', phone='0911111111'):
    with app.app_context():
        customer = KhachHang(hoten=name, sdt=phone, taikhoan=phone, matkhau=generate_password_hash('x'), trangthai='active')
        db.session.add(customer)
        db.session.commit()
        return customer.makh


# ------------------------------------------------------------------ UID normalization

@pytest.mark.parametrize('raw', ['FB:6E:4E:06', 'fb:6e:4e:06', 'fb6e4e06', ' FB-6E-4E-06 ', 'fb 6e 4e 06'])
def test_normalize_uid_accepts_common_formats(raw):
    assert normalize_uid(raw) == TEST_UID


def test_normalize_uid_supports_7_byte_uid():
    assert normalize_uid('04a1b2c3d4e5f6') == '04:A1:B2:C3:D4:E5:F6'


@pytest.mark.parametrize('raw', ['', 'XYZ', 'FB:6E:4E', 'FB:6E:4E:0', 'GG:6E:4E:06', 'FB:6E:4E:06:01', None, 123, 'A' * 100])
def test_normalize_uid_rejects_invalid(raw):
    with pytest.raises(RFIDError) as error:
        normalize_uid(raw)
    assert error.value.code == 'invalid_uid'


# ------------------------------------------------------------------ check-in API

def test_valid_card_with_appointment_checks_in(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW + timedelta(minutes=10))
    res = scan(client)
    body = res.get_json()
    assert res.status_code == 200, body
    assert body['success'] is True and body['status'] == 'checked_in'
    assert body['customer']['id'] == rfid_app.config['TEST_CUSTOMER_ID']
    assert body['customer']['name'] == 'Khách hàng Test'
    assert body['appointment']['id'] == malh and body['appointment']['status'] == AppointmentStatus.IN_PROGRESS
    status, note = appointment(rfid_app, malh)
    assert status == AppointmentStatus.IN_PROGRESS
    assert '[Check-in 10:00 04/11/2026 bởi thẻ RFID BINSPA_FRONTDESK_01]' in note
    with rfid_app.app_context():
        assert CustomerRFIDCard.query.one().last_used_at is not None


def test_pending_appointment_slightly_late_checks_in(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW - timedelta(minutes=20), status=AppointmentStatus.PENDING)
    res = scan(client)
    assert res.status_code == 200 and res.get_json()['status'] == 'checked_in'
    assert 'trễ 20 phút' in res.get_json()['message']
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.IN_PROGRESS


def test_lowercase_uid_is_normalized(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW)
    res = scan(client, uid='fb6e4e06')
    assert res.status_code == 200 and res.get_json()['status'] == 'checked_in'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.IN_PROGRESS


def test_unregistered_card(rfid_app, client):
    res = scan(client)
    assert res.status_code == 404
    assert {key:res.json[key] for key in ('success','status','message')} == {'success': False, 'status': 'card_not_registered', 'message': 'Thẻ chưa được đăng ký'}
    assert res.json['request_id'] == res.headers['X-Request-ID']


def test_invalid_uid(rfid_app, client):
    res = scan(client, uid='NOT-A-UID')
    assert res.status_code == 400 and res.get_json()['status'] == 'invalid_uid'


def test_wrong_device_key(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW)
    res = scan(client, key='wrong-key-wrong-key-wrong-key')
    assert res.status_code == 401 and res.get_json()['status'] == 'device_unauthorized'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.CONFIRMED


def test_key_of_another_device_is_rejected(rfid_app, client):
    add_card(rfid_app)
    res = scan(client, key='another-device-key-0123456789')
    assert res.status_code == 401 and res.get_json()['status'] == 'device_unauthorized'


def test_missing_device_key(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW)
    res = scan(client, key=None)
    assert res.status_code == 401 and res.get_json()['status'] == 'device_unauthorized'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.CONFIRMED


def test_unknown_device_id(rfid_app, client):
    res = scan(client, device='UNKNOWN_DEVICE')
    assert res.status_code == 401 and res.get_json()['status'] == 'device_unauthorized'


@pytest.mark.parametrize('payload', [None, [], {'uid': TEST_UID}, {'uid': TEST_UID, 'device_id': 'bad id with spaces'}])
def test_malformed_request_is_validation_error(rfid_app, client, payload):
    res = client.post('/api/iot/checkin', json=payload, headers=headers()) if payload is not None else \
        client.post('/api/iot/checkin', data='not json', headers=headers())
    assert res.status_code == 400 and res.get_json()['status'] == 'validation_error'


def test_iot_api_disabled_without_configured_keys(app, client):
    app.config['IOT_DEVICE_KEYS'] = ''
    res = scan(client)
    assert res.status_code == 503 and res.get_json()['status'] == 'iot_disabled'


def test_short_device_keys_are_ignored(app, client):
    app.config['IOT_DEVICE_KEYS'] = f'{DEVICE}=short'
    res = scan(client, key='short')
    assert res.status_code == 503 and res.get_json()['status'] == 'iot_disabled'


def test_no_appointment(rfid_app, client):
    add_card(rfid_app)
    add_appointment(rfid_app, NOW + timedelta(days=1))
    res = scan(client)
    assert res.status_code == 404 and res.get_json()['status'] == 'no_appointment'


def test_cancelled_appointment(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW, status=AppointmentStatus.CANCELLED)
    res = scan(client)
    assert res.status_code == 409 and res.get_json()['status'] == 'appointment_cancelled'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.CANCELLED


def test_completed_appointment(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW - timedelta(hours=1), status=AppointmentStatus.COMPLETED)
    res = scan(client)
    assert res.status_code == 409 and res.get_json()['status'] == 'appointment_completed'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.COMPLETED


def test_already_checked_in_appointment(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW, status=AppointmentStatus.IN_PROGRESS)
    res = scan(client)
    assert res.status_code == 200
    assert res.get_json()['success'] is True and res.get_json()['status'] == 'already_checked_in'
    assert appointment(rfid_app, malh) == (AppointmentStatus.IN_PROGRESS, '')


def test_rescan_is_idempotent(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW)
    assert scan(client).get_json()['status'] == 'checked_in'
    _, note_after_first = appointment(rfid_app, malh)
    for _ in range(3):
        res = scan(client)
        assert res.status_code == 200 and res.get_json()['status'] == 'already_checked_in'
    assert appointment(rfid_app, malh) == (AppointmentStatus.IN_PROGRESS, note_after_first)
    assert note_after_first.count('[Check-in') == 1


def test_rescan_after_window_still_reports_already_checked_in(rfid_app, client, monkeypatch):
    add_card(rfid_app)
    add_appointment(rfid_app, NOW)
    assert scan(client).get_json()['status'] == 'checked_in'
    monkeypatch.setattr(rfid_service, 'vn_now', lambda: NOW + timedelta(hours=1))
    assert scan(client).get_json()['status'] == 'already_checked_in'


def test_too_early(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW + timedelta(hours=2))
    res = scan(client)
    body = res.get_json()
    assert res.status_code == 409 and body['status'] == 'too_early'
    assert body['checkin_opens_at'] == '2026-11-04T11:30'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.CONFIRMED


def test_too_late(rfid_app, client):
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW - timedelta(hours=2))
    res = scan(client)
    assert res.status_code == 409 and res.get_json()['status'] == 'too_late'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.CONFIRMED


def test_window_boundaries_follow_config(rfid_app, client):
    rfid_app.config.update(RFID_CHECKIN_BEFORE_MINUTES=5, RFID_CHECKIN_AFTER_MINUTES=5)
    add_card(rfid_app)
    malh = add_appointment(rfid_app, NOW + timedelta(minutes=10))
    assert scan(client).get_json()['status'] == 'too_early'
    rfid_app.config.update(RFID_CHECKIN_BEFORE_MINUTES=10)
    assert scan(client).get_json()['status'] == 'checked_in'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.IN_PROGRESS


def test_picks_closest_appointment_when_customer_has_several(rfid_app, client):
    add_card(rfid_app)
    early = add_appointment(rfid_app, NOW - timedelta(minutes=25))
    close = add_appointment(rfid_app, NOW + timedelta(minutes=5))
    later = add_appointment(rfid_app, NOW + timedelta(hours=3))
    res = scan(client)
    assert res.get_json()['appointment']['id'] == close
    assert appointment(rfid_app, close)[0] == AppointmentStatus.IN_PROGRESS
    assert appointment(rfid_app, early)[0] == AppointmentStatus.CONFIRMED
    assert appointment(rfid_app, later)[0] == AppointmentStatus.CONFIRMED


def test_does_not_touch_other_customers_appointments(rfid_app, client):
    other = add_customer(rfid_app)
    add_card(rfid_app)
    add_card(rfid_app, uid='AA:BB:CC:DD', makh=other)
    other_apt = add_appointment(rfid_app, NOW, makh=other)
    res = scan(client)
    assert res.status_code == 404 and res.get_json()['status'] == 'no_appointment'
    assert appointment(rfid_app, other_apt)[0] == AppointmentStatus.CONFIRMED
    mine = add_appointment(rfid_app, NOW)
    assert scan(client).get_json()['appointment']['id'] == mine
    assert appointment(rfid_app, other_apt)[0] == AppointmentStatus.CONFIRMED


@pytest.mark.parametrize('status', ['locked', 'lost', 'revoked'])
def test_inactive_card_is_rejected(rfid_app, client, status):
    add_card(rfid_app, status=status)
    malh = add_appointment(rfid_app, NOW)
    res = scan(client)
    assert res.status_code == 403 and res.get_json()['status'] == 'card_inactive'
    assert appointment(rfid_app, malh)[0] == AppointmentStatus.CONFIRMED


def test_ping_requires_valid_device_key(rfid_app, client):
    assert client.get('/api/iot/ping', headers={'X-Device-Id': DEVICE}).status_code == 401
    assert client.get('/api/iot/ping', headers={'X-Device-Id': DEVICE, 'X-Device-Key': 'nope-nope-nope-nope'}).status_code == 401
    res = client.get('/api/iot/ping', headers={'X-Device-Id': DEVICE, 'X-Device-Key': KEY})
    assert res.status_code == 200 and res.get_json()['status'] == 'ok'


def test_device_key_is_never_logged(rfid_app, client, caplog):
    caplog.set_level('DEBUG')
    add_card(rfid_app)
    scan(client)
    scan(client, key='wrong-key-wrong-key-wrong-key')
    assert KEY not in caplog.text and 'wrong-key-wrong-key' not in caplog.text


# ------------------------------------------------------------------ concurrency

@pytest.fixture()
def file_app(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'rfid.db').as_posix()}"
    application = create_app(dict(TESTING=True, APP_ENV='testing', SQLALCHEMY_DATABASE_URI=url,
                                  SQLALCHEMY_ENGINE_OPTIONS=dict(connect_args={'timeout': 30}),
                                  SECRET_KEY='rfid-concurrency', JWT_SECRET_KEY='rfid-concurrency-at-least-32-characters!',
                                  IOT_DEVICE_KEYS=f'{DEVICE}={KEY}', ))
    monkeypatch.setattr(rfid_service, 'vn_now', lambda: NOW)
    with application.app_context():
        db.create_all()
        customer = KhachHang(hoten='Khách đồng thời', taikhoan='c', matkhau='x', trangthai='active')
        db.session.add(customer)
        db.session.flush()
        db.session.add(CustomerRFIDCard(makh=customer.makh, uid=TEST_UID, status='active'))
        apt = LichHen(makh=customer.makh, ngaygio=NOW, trangthai=AppointmentStatus.CONFIRMED)
        db.session.add(apt)
        db.session.commit()
        application.config['RACE_MALH'] = apt.malh
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def test_two_simultaneous_scans_check_in_once(file_app):
    barrier = Barrier(2)

    def worker(_):
        client = file_app.test_client()
        barrier.wait()
        res = scan(client)
        return res.status_code, res.get_json()['status']

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(worker, range(2)))
    assert sorted(s for _, s in results) == ['already_checked_in', 'checked_in'], results
    assert all(code == 200 for code, _ in results)
    with file_app.app_context():
        apt = db.session.get(LichHen, file_app.config['RACE_MALH'])
        assert apt.trangthai == AppointmentStatus.IN_PROGRESS
        assert apt.ghichu.count('[Check-in') == 1


# ------------------------------------------------------------------ card management (staff)

def token_headers(app, identity):
    with app.app_context():
        return {'Authorization': f'Bearer {create_access_token(identity=identity)}'}


@pytest.fixture()
def letan_headers(rfid_app):
    with rfid_app.app_context():
        role = ChucVu.query.first()
        staff = NhanVien(hoten='Lễ tân', taikhoan='letan_test', matkhau=generate_password_hash('x'),
                         macv=role.macv, role='letan', trangthai=True)
        db.session.add(staff)
        db.session.commit()
        manv = staff.manv
    return token_headers(rfid_app, f'staff:{manv}')


def test_enrollment_assigns_next_scanned_card(rfid_app, client, letan_headers):
    makh = rfid_app.config['TEST_CUSTOMER_ID']
    res = client.post(f'/api/admin/customers/{makh}/rfid-cards/enroll', json={'device_id': DEVICE}, headers=letan_headers)
    assert res.status_code == 201, res.get_json()
    enrollment = res.get_json()['enrollment']
    assert enrollment['status'] == 'pending' and enrollment['seconds_left'] > 0

    res = scan(client, uid='fb:6e:4e:06')
    assert res.status_code == 200
    assert res.get_json()['status'] == 'card_assigned' and res.get_json()['card']['uid'] == TEST_UID

    polled = client.get(f"/api/admin/rfid/enrollments/{enrollment['id']}", headers=letan_headers).get_json()['enrollment']
    assert polled['status'] == 'completed' and polled['uid'] == TEST_UID
    cards = client.get(f'/api/admin/customers/{makh}/rfid-cards', headers=letan_headers).get_json()
    assert cards['current']['uid'] == TEST_UID and cards['current']['status'] == 'active'

    # The following scan is a normal check-in again.
    add_appointment(rfid_app, NOW)
    assert scan(client).get_json()['status'] == 'checked_in'


def test_enrollment_rejects_card_of_another_customer(rfid_app, client, letan_headers):
    other = add_customer(rfid_app)
    add_card(rfid_app, makh=other)
    makh = rfid_app.config['TEST_CUSTOMER_ID']
    enrollment = client.post(f'/api/admin/customers/{makh}/rfid-cards/enroll', json={}, headers=letan_headers).get_json()['enrollment']
    res = scan(client)
    assert res.status_code == 409 and res.get_json()['status'] == 'card_in_use'
    polled = client.get(f"/api/admin/rfid/enrollments/{enrollment['id']}", headers=letan_headers).get_json()['enrollment']
    assert polled['status'] == 'failed' and polled['error'] == 'card_in_use'
    with rfid_app.app_context():
        assert CustomerRFIDCard.query.filter_by(uid=TEST_UID).one().makh == other


def test_expired_or_cancelled_enrollment_does_not_assign(rfid_app, client, letan_headers):
    makh = rfid_app.config['TEST_CUSTOMER_ID']
    enrollment = client.post(f'/api/admin/customers/{makh}/rfid-cards/enroll', json={}, headers=letan_headers).get_json()['enrollment']
    res = client.post(f"/api/admin/rfid/enrollments/{enrollment['id']}/cancel", headers=letan_headers)
    assert res.get_json()['enrollment']['status'] == 'cancelled'
    assert scan(client).get_json()['status'] == 'card_not_registered'

    client.post(f'/api/admin/customers/{makh}/rfid-cards/enroll', json={}, headers=letan_headers)
    with rfid_app.app_context():
        RFIDEnrollment.query.filter_by(status='pending').update({RFIDEnrollment.expires_at: rfid_service.vn_now() - timedelta(seconds=1)})
        db.session.commit()
    assert scan(client).get_json()['status'] == 'card_not_registered'


def test_new_enrollment_supersedes_previous_one_on_same_reader(rfid_app, client, letan_headers):
    first_customer = rfid_app.config['TEST_CUSTOMER_ID']
    second_customer = add_customer(rfid_app)
    first = client.post(f'/api/admin/customers/{first_customer}/rfid-cards/enroll', json={'device_id': DEVICE},
                        headers=letan_headers).get_json()['enrollment']
    client.post(f'/api/admin/customers/{second_customer}/rfid-cards/enroll', json={'device_id': DEVICE}, headers=letan_headers)
    assert scan(client).get_json()['customer']['id'] == second_customer
    polled = client.get(f"/api/admin/rfid/enrollments/{first['id']}", headers=letan_headers).get_json()['enrollment']
    assert polled['status'] == 'cancelled' and polled['error'] == 'superseded'


def test_manual_assign_replace_lock_and_remove(rfid_app, client, letan_headers):
    makh = rfid_app.config['TEST_CUSTOMER_ID']
    res = client.post(f'/api/admin/customers/{makh}/rfid-cards', json={'uid': 'fb6e4e06'}, headers=letan_headers)
    assert res.status_code == 200 and res.get_json()['card']['uid'] == TEST_UID
    old_id = res.get_json()['card']['id']

    # Đổi thẻ: thẻ cũ thành đã gỡ, thẻ mới là thẻ đang dùng.
    res = client.post(f'/api/admin/customers/{makh}/rfid-cards', json={'uid': '11:22:33:44'}, headers=letan_headers)
    new_id = res.get_json()['card']['id']
    data = client.get(f'/api/admin/customers/{makh}/rfid-cards', headers=letan_headers).get_json()
    assert data['current']['id'] == new_id
    assert {c['id']: c['status'] for c in data['cards']} == {old_id: 'revoked', new_id: 'active'}
    assert scan(client).get_json()['status'] == 'card_inactive'

    assert client.patch(f'/api/admin/rfid-cards/{new_id}', json={'status': 'locked'}, headers=letan_headers).status_code == 200
    assert scan(client, uid='11223344').get_json()['status'] == 'card_inactive'
    assert client.patch(f'/api/admin/rfid-cards/{new_id}', json={'status': 'active'}, headers=letan_headers).status_code == 200
    assert scan(client, uid='11223344').get_json()['status'] == 'no_appointment'
    assert client.patch(f'/api/admin/rfid-cards/{new_id}', json={'status': 'revoked'}, headers=letan_headers).status_code == 200
    res = client.patch(f'/api/admin/rfid-cards/{new_id}', json={'status': 'active'}, headers=letan_headers)
    assert res.status_code == 409 and res.get_json()['code'] == 'card_inactive'

    # Thẻ đã gỡ có thể gán lại cho khách khác.
    other = add_customer(rfid_app)
    res = client.post(f'/api/admin/customers/{other}/rfid-cards', json={'uid': '11:22:33:44'}, headers=letan_headers)
    assert res.status_code == 200


def test_manual_assign_rejects_card_held_by_another_customer(rfid_app, client, letan_headers):
    other = add_customer(rfid_app)
    add_card(rfid_app, makh=other)
    res = client.post(f"/api/admin/customers/{rfid_app.config['TEST_CUSTOMER_ID']}/rfid-cards", json={'uid': TEST_UID},
                      headers=letan_headers)
    assert res.status_code == 409 and res.get_json()['code'] == 'card_in_use'


def test_manual_assign_validates_uid_and_customer(rfid_app, client, letan_headers):
    makh = rfid_app.config['TEST_CUSTOMER_ID']
    assert client.post(f'/api/admin/customers/{makh}/rfid-cards', json={'uid': 'zz'}, headers=letan_headers).get_json()['code'] == 'invalid_uid'
    res = client.post('/api/admin/customers/999999/rfid-cards', json={'uid': TEST_UID}, headers=letan_headers)
    assert res.status_code == 404 and res.get_json()['code'] == 'customer_not_found'


def test_customer_and_technician_cannot_manage_cards(rfid_app, client, customer_auth_headers, staff_auth_headers):
    makh = rfid_app.config['TEST_CUSTOMER_ID']
    for auth in (customer_auth_headers, staff_auth_headers):
        assert client.post(f'/api/admin/customers/{makh}/rfid-cards', json={'uid': TEST_UID}, headers=auth).status_code == 403
        assert client.post(f'/api/admin/customers/{makh}/rfid-cards/enroll', json={}, headers=auth).status_code == 403
        assert client.get(f'/api/admin/customers/{makh}/rfid-cards', headers=auth).status_code == 403
    assert client.post(f'/api/admin/customers/{makh}/rfid-cards', json={'uid': TEST_UID}).status_code == 401
    with rfid_app.app_context():
        assert CustomerRFIDCard.query.count() == 0


def test_devices_endpoint_never_returns_keys(rfid_app, client, admin_auth_headers):
    res = client.get('/api/admin/rfid/devices', headers=admin_auth_headers)
    assert res.get_json()['devices'] == ['BINSPA_FRONTDESK_01', 'BINSPA_SPARE']
    assert KEY not in res.get_data(as_text=True)


def test_customer_list_includes_current_card(rfid_app, client, admin_auth_headers):
    add_card(rfid_app)
    rows = client.get('/api/admin/customers/list', headers=admin_auth_headers).get_json()
    mine = next(r for r in rows if r['makh'] == rfid_app.config['TEST_CUSTOMER_ID'])
    assert mine['rfid_uid'] == TEST_UID and mine['rfid_status'] == 'active'


def test_manual_staff_check_in_still_works(app, client, admin_auth_headers):
    """Regression: refactor of check_in_appointment keeps the desk check-in behaviour."""
    from app.services.appointment_service import vn_now
    malh = add_appointment(app, vn_now().replace(second=0, microsecond=0))
    res = client.post(f'/api/admin/appointments/{malh}/check-in', headers=admin_auth_headers)
    assert res.status_code == 200, res.get_json()
    status, note = appointment(app, malh)
    assert status == AppointmentStatus.IN_PROGRESS and '[Check-in' in note and 'bởi Admin Test' in note
