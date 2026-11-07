"""Day boundaries must agree for UTC service payments and Vietnam packages."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import HoaDon, ThanhToan, GoiDichVuPurchase
from app.services import analytics_service as analytics, billing_service as billing
from app.time_utils import VIETNAM_TZ, to_vietnam, vn_to_utc_naive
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
                                ngaythanhtoan=vn_to_utc_naive(local))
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
