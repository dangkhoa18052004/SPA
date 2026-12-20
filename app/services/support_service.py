"""Temporary, individual shifts. Membership and branch management never change."""
from datetime import datetime, timedelta

from ..extensions import db
from ..models import CaLam, NhanVien, LichHen, CommissionEntry
from ..operations_models import (Branch, BranchMembership, SupportShift, AttendanceEvent,
    AttendanceSession, AttendanceAdjustment)
from . import attendance_service as att, appointment_service as bookings


def _now():
    return att.now_utc().astimezone(att.LOCAL).replace(tzinfo=None)


def _lock_staff(staff_id):
    bookings.lock_booking_schedule()
    person = NhanVien.query.filter_by(manv=staff_id).with_for_update().first()
    if not person:
        raise att.OperationsError('Không tìm thấy nhân viên', 404)
    return person


def _check_bookings(staff_id, start, end):
    free, _, _ = bookings.booking_conflicts(staff_id, start, int((end - start).total_seconds() / 60))
    if not free:
        raise att.OperationsError(f'Nhân viên có lịch khách trùng ca ngày {start:%d/%m/%Y}. Hãy đổi lịch trước.', 409)


def create(actor, staff_id, data):
    if att.simple_mode():
        raise att.OperationsError('Điều động cần chế độ chấm công theo ca tại nhiều cơ sở', 409)
    staff = _lock_staff(staff_id)
    memberships = BranchMembership.query.filter_by(staff_id=staff_id).all()
    if not staff.trangthai or len(memberships) != 1:
        raise att.OperationsError('Nhân viên cần đang hoạt động và thuộc một cơ sở chính', 409)
    home = memberships[0].branch_id
    target = att.integer(data.get('branch_id'), 'Cơ sở hỗ trợ', 1, 2147483647)
    if home == target:
        raise att.OperationsError('Chọn cơ sở khác cơ sở chính')
    for branch_id in sorted([home, target]):
        att.lock_branch(branch_id)
    try:
        first, last = [datetime.strptime(data[k], '%Y-%m-%d').date() for k in ('from_date', 'to_date')]
        start, end = [datetime.strptime(data[k], '%H:%M').time() for k in ('start_time', 'end_time')]
    except (KeyError, TypeError, ValueError):
        raise att.OperationsError('Cần ngày và giờ bắt đầu, kết thúc hợp lệ')
    if not 0 <= (last - first).days < 31 or end <= start:
        raise att.OperationsError('Chọn từ 1 đến 31 ngày và giờ kết thúc sau giờ bắt đầu trong ngày')
    if datetime.combine(first, end) <= _now():
        raise att.OperationsError('Không thể tạo ca đã kết thúc')
    reason = att.reason_text(data.get('reason'))
    allowance = att.integer(data.get('allowance', 0), 'Phụ cấp mỗi ca', 0, 2147483647)
    existing = [att.shift_bounds(s) for s in staff.calam.filter(
        CaLam.ngay.between(first - timedelta(days=1), last))]
    rows = []
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        for branch_id in (home, target):
            att.ensure_unlocked(branch_id, day)
        begin, finish = datetime.combine(day, start), datetime.combine(day, end)
        if any(a < finish.replace(tzinfo=att.LOCAL) and b > begin.replace(tzinfo=att.LOCAL) for a, b in existing):
            raise att.OperationsError(f'Trùng ca ngày {day:%d/%m/%Y}. Hãy tách hoặc đổi ca hiện có trước.', 409)
        _check_bookings(staff_id, begin, finish)
        shift = CaLam(branch_id=target, ngay=day, giobatdau=start, gioketthuc=end,
                      sogio=(finish - begin).total_seconds() / 3600, hesoluong=1)
        staff.calam.append(shift)
        db.session.flush()
        row = SupportShift(shift_id=shift.maca, home_id=home, branch_id=target, staff_id=staff_id,
            work_date=day, start_time=start, end_time=end, reason=reason, allowance=allowance)
        db.session.add(row)
        db.session.flush()
        att.audit(actor, target, 'support_created', row, None, dict(staff_id=staff_id,
            shift_id=shift.maca, home_id=home, work_date=str(day), start_time=str(start),
            end_time=str(end), allowance=allowance), reason)
        rows.append(row.id)
    return rows


def cancel(actor, staff_id, row_id):
    staff = _lock_staff(staff_id)
    row = SupportShift.query.filter_by(id=row_id, staff_id=staff_id).with_for_update().first()
    if not row or not row.shift_id:
        raise att.OperationsError('Không tìm thấy ca đang điều động', 404)
    for branch_id in sorted([row.home_id, row.branch_id]):
        att.lock_branch(branch_id)
        att.ensure_unlocked(branch_id, row.work_date)
    start = datetime.combine(row.work_date, row.start_time)
    if start <= _now() or any(model.query.filter_by(shift_id=row.shift_id).first()
                              for model in (AttendanceEvent, AttendanceSession, AttendanceAdjustment)):
        raise att.OperationsError('Không thể hủy ca đã bắt đầu hoặc có nhật ký công', 409)
    _check_bookings(staff_id, start, datetime.combine(row.work_date, row.end_time))
    shift = db.session.get(CaLam, row.shift_id)
    att.audit(actor, row.branch_id, 'support_cancelled', row, dict(shift_id=row.shift_id),
              None, 'Hủy ca điều động trước giờ làm')
    row.shift_id = None
    staff.calam.remove(shift)
    db.session.flush()
    db.session.delete(shift)


def history(staff_id):
    rows = SupportShift.query.filter_by(staff_id=staff_id).order_by(
        SupportShift.work_date.desc(), SupportShift.start_time.desc(), SupportShift.id.desc()).all()
    names = dict(db.session.query(Branch.id, Branch.name).all())
    now = _now()
    result = []
    totals = {}
    if rows:
        entries = db.session.query(LichHen.branch_id, LichHen.ngaygio, CommissionEntry.amount).join(
            CommissionEntry, CommissionEntry.malh == LichHen.malh).filter(
            CommissionEntry.manv == staff_id, CommissionEntry.status == 'active',
            LichHen.ngaygio >= datetime.combine(rows[-1].work_date, datetime.min.time()),
            LichHen.ngaygio < datetime.combine(rows[0].work_date + timedelta(days=1), datetime.min.time()))
        for branch_id, when, amount in entries:
            totals.setdefault((branch_id, when.date()), []).append((when.time(), amount))
    for row in rows:
        amount = sum(value for t, value in totals.get((row.branch_id, row.work_date), [])
                     if row.shift_id and row.start_time <= t < row.end_time)
        result.append(dict(id=row.id, home=names[row.home_id], branch=names[row.branch_id],
            work_date=str(row.work_date), start_time=row.start_time.strftime('%H:%M'),
            end_time=row.end_time.strftime('%H:%M'), reason=row.reason, allowance=row.allowance,
            commission=str(amount), status='cancelled' if not row.shift_id else
            'upcoming' if now < datetime.combine(row.work_date, row.start_time) else
            'active' if now < datetime.combine(row.work_date, row.end_time) else 'ended'))
    return result
