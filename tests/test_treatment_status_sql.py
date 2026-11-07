"""The paginated SQL status predicate must match detail semantics on both DBs."""
from datetime import datetime, time, timedelta

from app.extensions import db
from app.models import (KhachHang, DichVu, GoiDichVu, GoiDichVuPurchase, TheLieuTrinh,
                        TheLieuTrinhItem, LieuTrinhUsage, LichHen)
from app.services import package_service as service
from test_fresh_migration import db_url, make_app  # noqa: F401


def test_sql_status_parity_on_sqlite_and_postgres(db_url, make_app):
    app = make_app(db_url)
    with app.app_context():
        db.create_all()
        now = service.local_now()
        midnight = datetime.combine(now.date(), time.min)
        customer = KhachHang(hoten='SQL status fixture', taikhoan='status-fixture', matkhau='offline-only')
        active = DichVu(tendv='Active', gia=100000, thoiluong=30, active=True)
        inactive = DichVu(tendv='Inactive', gia=100000, thoiluong=30, active=False)
        package = GoiDichVu(tengoi='Status fixture', giagoi=100000, validity_months=6)
        db.session.add_all([customer, active, inactive, package])
        db.session.flush()
        cases = [
            ('active', 'package', None, None, None, active, 'active'),
            ('active', 'package', None, None, 'consumed', active, 'used_up'),
            ('cancelled', 'package', None, None, None, active, 'cancelled'),
            ('expired', 'package', midnight-timedelta(days=1), None, None, active, 'expired'),
            ('expired', 'gift', midnight-timedelta(days=1), None, None, active, 'active'),
            ('active', 'package', None, midnight+timedelta(days=1), None, active, 'expired'),
            ('active', 'package', midnight, None, None, active, 'active'),
            ('active', 'package', midnight-timedelta(days=1), None, None, active, 'expired'),
            ('active', 'package', None, None, None, inactive, 'expired'),
            ('expired', 'package', None, None, None, active, 'expired'),
            ('active', 'package', None, None, 'reserved', active, 'active'),
        ]
        expected = {}
        for status, source, expiry, valid_from, usage, svc, result in cases:
            purchase = GoiDichVuPurchase(makh=customer.makh, magoi=package.magoi, amount=100000,
                payment_method='cash', status='paid', created_at=now, paid_at=now,
                snapshot_json={'tengoi': package.tengoi})
            db.session.add(purchase)
            db.session.flush()
            record = TheLieuTrinh(makh=customer.makh, magoi=package.magoi, purchase_id=purchase.id,
                purchased_at=now, activated_at=now, status=status, expires_at=expiry)
            db.session.add(record)
            db.session.flush()
            item = TheLieuTrinhItem(mathe=record.mathe, madv=svc.madv, total_sessions=1,
                unit_value_snapshot=100000, regular_price_snapshot=100000,
                source_type=source, valid_from=valid_from)
            db.session.add(item)
            db.session.flush()
            if usage:
                appointment = LichHen(makh=customer.makh, ngaygio=now, trangthai='confirmed')
                db.session.add(appointment)
                db.session.flush()
                db.session.add(LieuTrinhUsage(mathe=record.mathe, the_item_id=item.id,
                    malh=appointment.malh, madv=svc.madv, state=usage, reserved_at=now))
            expected[record.mathe] = result
        db.session.commit()
        for record in TheLieuTrinh.query.all():
            assert service.serialize_treatment(record)['status'] == expected[record.mathe]
        for status in ('active', 'used_up', 'expired', 'cancelled'):
            actual = {r.mathe for r in TheLieuTrinh.query.filter(service.treatment_status_filter(status)).all()}
            assert actual == {id for id, value in expected.items() if value == status}
