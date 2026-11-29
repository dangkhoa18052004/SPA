"""F05/F12: bộ lọc lịch hẹn admin đủ trạng thái, nút Xóa bộ lọc luôn hiện, hồ sơ không lộ mã trạng thái."""
import re
from datetime import date, datetime, time

from app.extensions import db
from app.models import LichHen, AppointmentStatus


def _read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()








def test_api_filters_merge_legacy_pending_into_confirmed(app, client, admin_auth_headers):
    today = date.today()
    with app.app_context():
        for status in (AppointmentStatus.PENDING, AppointmentStatus.IN_PROGRESS, AppointmentStatus.CONFIRMED):
            db.session.add(LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'],
                                   ngaygio=datetime.combine(today, time(10)), trangthai=status))
        db.session.commit()
    for status in ('pending', 'confirmed', 'in_progress'):
        r = client.get(f'/api/admin/appointments?start_date={today}&end_date={today}&status={status}',
                       headers=admin_auth_headers)
        assert r.status_code == 200
        rows = r.get_json()
        expected = 'confirmed' if status == 'pending' else status
        assert len(rows) == (2 if expected == 'confirmed' else 1)
        assert all(row['trangthai'] == expected and row['permissions']['canConfirm'] is False for row in rows)
    stats = client.get('/api/admin/appointments/statistics', headers=admin_auth_headers).json['statistics']
    assert stats['pending'] == 0 and stats['confirmed'] == 2 and stats['total'] == 3
    with app.app_context():
        from app.services.analytics_service import appointment_stats
        chart = appointment_stats(str(today), str(today))['chart_data']
        assert chart['labels'] == ['Đã xác nhận', 'Đang thực hiện', 'Đã hoàn thành', 'Đã hủy']
        assert chart['datasets'][0]['data'] == [2, 1, 0, 0]




def test_my_appointments_returns_vietnamese_label(app, client, customer_auth_headers):
    with app.app_context():
        db.session.add(LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'],
                               ngaygio=datetime.combine(date.today(), time(11)), trangthai=AppointmentStatus.IN_PROGRESS))
        db.session.commit()
    rows = client.get('/api/appointments/my-appointments', headers=customer_auth_headers).get_json()['appointments']
    assert rows[0]['trangthai_vi'] == 'Đang thực hiện'


def test_customer_reads_legacy_pending_as_confirmed_without_rewriting_history(app, client, customer_auth_headers):
    with app.app_context():
        old = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'],
                      ngaygio=datetime.combine(date.today(), time(11)), trangthai='pending')
        new = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'],
                      ngaygio=datetime.combine(date.today(), time(12)))
        db.session.add_all([old, new]); db.session.commit()
        old_id = old.malh
        assert new.trangthai == 'confirmed'
    rows = client.get('/api/appointments/my-appointments', headers=customer_auth_headers).json['appointments']
    assert len(rows) == 2 and all(row['trangthai'] == 'confirmed' and row['trangthai_vi'] == 'Đã xác nhận' for row in rows)
    with app.app_context():
        assert db.session.get(LichHen, old_id).trangthai == 'pending'
