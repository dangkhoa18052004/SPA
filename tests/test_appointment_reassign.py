"""Đổi KTV trên lịch hẹn (KTV nghỉ đột xuất) và hoa hồng đi theo người thực hiện."""
from datetime import datetime, time
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import AppointmentStatus, CaLam, ChiTietLichHen, CommissionEntry, DichVu, LichHen, nhanvien_calam
from app.services import appointment_service, commission_service, package_service as ps

from test_phase4_packages_care import package_data  # noqa: F401


@pytest.fixture()
def desk(app, package_data):
    """Hai KTV cùng có ca 08:00–12:00 hôm nay; lịch 10:00 đang gán cho KTV 1."""
    today = ps.local_now().date()
    with app.app_context():
        service = db.session.get(DichVu, package_data['service'])
        service.commission_percent, service.commission_fixed = Decimal('10'), None
        shift = CaLam(ngay=today, giobatdau=time(8), gioketthuc=time(12), sogio=4)
        db.session.add(shift); db.session.flush()
        for key in ('TEST_STAFF_ID', 'TEST_STAFF2_ID'):
            db.session.execute(nhanvien_calam.insert().values(manv=app.config[key], maca=shift.maca))
        apt = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'],
                      ngaygio=datetime.combine(today, time(10)), trangthai=AppointmentStatus.CONFIRMED)
        db.session.add(apt); db.session.flush()
        db.session.add(ChiTietLichHen(malh=apt.malh, madv=service.madv))
        db.session.commit()
        return dict(malh=apt.malh, b=app.config['TEST_STAFF_ID'], c=app.config['TEST_STAFF2_ID'])


def assign(client, headers, malh, manv):
    return client.post(f'/api/admin/appointments/{malh}/assign', headers=headers, json={'manv': manv})


def set_status(client, headers, malh, status):
    return client.put(f'/api/admin/appointments/{malh}', headers=headers, json={'trangthai': status})


def state(app, malh):
    with app.app_context():
        apt = db.session.get(LichHen, malh)
        entries = [(e.manv, e.amount, e.status) for e in CommissionEntry.query.filter_by(malh=malh)]
        return apt.manv, apt.trangthai, apt.ghichu or '', entries


def test_reassign_before_completion_pays_new_technician(app, client, admin_auth_headers, desk):
    r = assign(client, admin_auth_headers, desk['malh'], desk['c'])
    assert r.status_code == 200, r.json
    manv, _, note, _ = state(app, desk['malh'])
    assert manv == desk['c'] and '[Đổi nhân viên' in note and '→ Nhân viên Test 2 bởi Admin Test' in note

    assert client.post(f"/api/admin/appointments/{desk['malh']}/complete", headers=admin_auth_headers).status_code == 200
    assert state(app, desk['malh'])[3] == [(desk['c'], Decimal('30000.00'), 'active')]


def test_in_progress_can_be_reassigned(app, client, admin_auth_headers, desk):
    with app.app_context():
        db.session.get(LichHen, desk['malh']).trangthai = AppointmentStatus.IN_PROGRESS
        db.session.commit()
    assert assign(client, admin_auth_headers, desk['malh'], desk['c']).status_code == 200


@pytest.mark.parametrize('status', [AppointmentStatus.COMPLETED, AppointmentStatus.CANCELLED])
def test_final_appointments_cannot_be_reassigned(app, client, admin_auth_headers, desk, status):
    with app.app_context():
        db.session.get(LichHen, desk['malh']).trangthai = status
        db.session.commit()
    r = assign(client, admin_auth_headers, desk['malh'], desk['c'])
    assert r.status_code == 400 and 'Mở lại lịch' in r.json['msg']
    r = client.put(f"/api/admin/appointments/{desk['malh']}", headers=admin_auth_headers, json={'manv': desk['c']})
    assert r.status_code == 400
    assert state(app, desk['malh'])[0] == desk['b']


def test_reopen_reassign_complete_moves_unsettled_commission(app, client, admin_auth_headers, desk):
    malh = desk['malh']
    assert client.post(f'/api/admin/appointments/{malh}/complete', headers=admin_auth_headers).status_code == 200
    assert state(app, malh)[3] == [(desk['b'], Decimal('30000.00'), 'active')]
    assert set_status(client, admin_auth_headers, malh, AppointmentStatus.IN_PROGRESS).status_code == 200
    assert state(app, malh)[3][0][2] == 'voided'
    assert assign(client, admin_auth_headers, malh, desk['c']).status_code == 200
    assert client.post(f'/api/admin/appointments/{malh}/complete', headers=admin_auth_headers).status_code == 200
    assert state(app, malh)[3] == [(desk['c'], Decimal('30000.00'), 'active')]  # một bản ghi, đúng người làm


def test_settled_commission_blocks_reassign(app, client, admin_auth_headers, desk, monkeypatch):
    malh = desk['malh']
    client.post(f'/api/admin/appointments/{malh}/complete', headers=admin_auth_headers)
    set_status(client, admin_auth_headers, malh, AppointmentStatus.IN_PROGRESS)
    monkeypatch.setattr(commission_service, 'settled_for_appointment', lambda m: m == malh)
    r = assign(client, admin_auth_headers, malh, desk['c'])
    assert r.status_code == 409 and 'bảng lương' in r.json['msg']
    assert state(app, malh)[0] == desk['b']


def test_settled_commission_stays_with_original_on_recomplete(app, client, admin_auth_headers, desk, monkeypatch):
    """Phòng thủ: kể cả khi lịch đã bị đổi người bằng đường khác, bản ghi đã chốt lương không bị chuyển."""
    malh = desk['malh']
    client.post(f'/api/admin/appointments/{malh}/complete', headers=admin_auth_headers)
    set_status(client, admin_auth_headers, malh, AppointmentStatus.IN_PROGRESS)
    with app.app_context():
        db.session.get(LichHen, malh).manv = desk['c']
        db.session.commit()
    monkeypatch.setattr(commission_service, '_is_settled', lambda _id: True)
    client.post(f'/api/admin/appointments/{malh}/complete', headers=admin_auth_headers)
    assert state(app, malh)[3] == [(desk['b'], Decimal('30000.00'), 'active')]


def test_unavailable_or_same_staff(app, client, admin_auth_headers, desk):
    with app.app_context():
        db.session.execute(nhanvien_calam.delete().where(nhanvien_calam.c.manv == desk['c']))
        db.session.commit()
    r = assign(client, admin_auth_headers, desk['malh'], desk['c'])
    assert r.status_code == 409 and 'không khả dụng' in r.json['msg']
    assert assign(client, admin_auth_headers, desk['malh'], desk['b']).status_code == 200
    assert '[Đổi nhân viên' not in state(app, desk['malh'])[2]


def test_technician_cannot_hand_off_own_appointment(app, client, staff_auth_headers, desk):
    r = client.put(f"/api/admin/appointments/{desk['malh']}", headers=staff_auth_headers, json={'manv': desk['c']})
    assert r.status_code == 403
    assert assign(client, staff_auth_headers, desk['malh'], desk['c']).status_code == 403
    assert state(app, desk['malh'])[0] == desk['b']


def test_staff_change_note_hidden_from_customer(app, client, admin_auth_headers, customer_auth_headers, desk):
    assign(client, admin_auth_headers, desk['malh'], desk['c'])
    note, events = appointment_service.split_notes(state(app, desk['malh'])[2])
    assert note == '' and 'Đổi nhân viên' in events


def test_permissions_flag(app, client, admin_auth_headers, desk):
    rows = client.get('/api/admin/appointments', headers=admin_auth_headers).json
    rows = rows['appointments'] if isinstance(rows, dict) else rows
    row = next(r for r in rows if r['malh'] == desk['malh'])
    assert row['permissions']['canChangeStaff'] is True


def test_settled_for_appointment_reads_payroll_claims(app, client, admin_auth_headers, desk):
    from app.operations_models import PayrollCommissionClaim
    malh = desk['malh']
    client.post(f'/api/admin/appointments/{malh}/complete', headers=admin_auth_headers)
    with app.app_context():
        assert commission_service.settled_for_appointment(malh) is False
        entry = CommissionEntry.query.filter_by(malh=malh).one()
        db.session.execute(PayrollCommissionClaim.__table__.insert().values(
            commission_id=entry.id, line_id=1, branch_id=1, settled_amount=entry.amount, revision=1))
        assert commission_service.settled_for_appointment(malh) is True
        assert commission_service._is_settled(entry.id) is True
        db.session.rollback()
