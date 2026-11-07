"""New payments share VN storage; protocol epochs and aware instants stay exact."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import HoaDon, ThanhToan, GoiDichVuPurchase, LichHen
from app.services import analytics_service as analytics, billing_service as billing
from app.time_utils import VIETNAM_TZ, to_vietnam, vn_to_utc_naive, vn_from_timestamp, unix_seconds, vn_iso
from test_phase4_packages_care import package_data, activate  # noqa: F401


@pytest.mark.parametrize('day', ['2026-11-07', '2026-12-31', '2027-01-01', '2028-02-29'])
def test_revenue_day_boundaries(app, client, customer_auth_headers, admin_auth_headers, package_data, day):
    activate(client, customer_auth_headers, admin_auth_headers, package_data)
    midnight = datetime.fromisoformat(day)
    with app.app_context():
        purchase = GoiDichVuPurchase.query.one()
        purchase.paid_at = midnight + timedelta(minutes=30)
        amounts = []
        # Every minute near the former 07:00 cutoff, plus exact day edges.
        for seconds in (-1, 0, 1800, 6 * 3600 + 59 * 60, 7 * 3600, 86399, 86400):
            local = midnight + timedelta(seconds=seconds)
            invoice = HoaDon(makh=package_data['customer'], manv=app.config['TEST_STAFF_ID'],
                             tongtien=100, trangthai='Đã thanh toán')
            db.session.add(invoice)
            db.session.flush()
            payment = ThanhToan(mahd=invoice.mahd, sotien=100, phuongthuc='Tiền mặt',
                                ngaythanhtoan=local)
            db.session.add(payment)
            if 0 <= seconds < 86400:
                amounts.append(Decimal(100))
                assert billing.timestamp(payment.ngaythanhtoan).startswith(day)
        db.session.commit()
        chart = analytics.revenue_timeseries(day, day)
        assert chart['service_revenue'] == sum(amounts) == 500
        assert chart['package_revenue'] == 1200000
        assert chart['total_revenue'] == 1200500
        assert chart['chart_data']['datasets'][0]['data'] == [1200500]
        start, end = midnight, midnight + timedelta(days=1, microseconds=-1)
        assert analytics.revenue_breakdown(start, end)['service_transactions'] == 5


def test_explicit_source_and_aware_instants():
    utc = datetime(2026, 12, 31, 17, 30)
    local = datetime(2027, 1, 1, 0, 30)
    assert to_vietnam(utc).isoformat() == '2027-01-01T00:30:00+07:00'
    assert to_vietnam(local, source=VIETNAM_TZ).replace(tzinfo=None) == local
    assert to_vietnam(utc.replace(tzinfo=timezone.utc)).replace(tzinfo=None) == local
    assert vn_to_utc_naive(local) == utc
    assert billing.timestamp(None) is None


def test_protocol_epoch_and_totp_are_not_shifted(monkeypatch):
    from app.services import staff_security_service as security
    # UTC epoch 59 seconds is 07:00:59 VN, TOTP counter 1 in both representations.
    instant = datetime(1970, 1, 1, 0, 0, 59, tzinfo=timezone.utc)
    wall = datetime(1970, 1, 1, 7, 0, 59)
    assert unix_seconds(instant) == unix_seconds(wall) == 59
    assert vn_from_timestamp(59) == wall
    monkeypatch.setattr(security, 'now', lambda: wall)
    secret = 'JBSWY3DPEHPK3PXP'  # public test-only secret
    assert security.matching_counter(secret, security.otp_at(secret, 1)) == 1
    assert vn_iso(instant) == '1970-01-01T07:00:59+07:00'
    assert datetime.fromisoformat(vn_iso(instant)).timestamp() == instant.timestamp()


def test_booking_offset_is_normalized_before_comparing_and_storing(app, client, customer_auth_headers, package_data):
    wall = package_data['slot']
    instant = wall.replace(tzinfo=VIETNAM_TZ).astimezone(timezone.utc)
    response = client.post('/api/appointments/create', headers=customer_auth_headers, json={
        'madv_list': [package_data['service']], 'ngaygio': instant.isoformat()})
    assert response.status_code == 201, response.json
    returned = datetime.fromisoformat(response.json['appointment']['ngaygio'])
    assert returned == instant and returned.utcoffset() == timedelta(hours=7)
    with app.app_context():
        record = db.session.get(LichHen, response.json['appointment']['malh'])
        assert record.ngaygio == wall
