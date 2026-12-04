"""Fill a date range with branch shifts and assign each branch's active staff.

The function does not commit or send messages. The caller owns backup and commit.
"""
from datetime import datetime, timedelta
from app.extensions import db
from app.models import CaLam, NhanVien, DangKyCaLam, BangLuongChiTiet
from app.operations_models import Branch, BranchMembership, AttendanceSession, AttendanceEvent, AttendanceAdjustment
from app.services import attendance_service as attendance


def fill_branch_shifts(actor, start_date, end_date, start_time, end_time, *, apply=False):
    if actor.role != 'admin':
        raise attendance.OperationsError('Chỉ admin được phân ca hàng loạt', 403)
    if end_date < start_date or (end_date-start_date).days > 365:
        raise ValueError('Khoảng ngày không hợp lệ')
    duration=(datetime.combine(start_date,end_time)-datetime.combine(start_date,start_time)).total_seconds()/3600
    if duration <= 0:duration += 24
    branches=Branch.query.filter_by(active=True).order_by(Branch.id).all()
    if not branches:raise ValueError('Chưa có cơ sở đang hoạt động')
    if apply:
        for branch in branches:attendance.lock_branch(branch.id)
    days=[start_date+timedelta(days=n) for n in range((end_date-start_date).days+1)]
    shifts=CaLam.query.filter(CaLam.ngay.between(start_date,end_date),CaLam.branch_id.in_([b.id for b in branches])).all()
    protected=set()
    ids=[s.maca for s in shifts]
    if ids:
        for model,column in [(AttendanceSession,AttendanceSession.shift_id),(AttendanceEvent,AttendanceEvent.shift_id),
                             (AttendanceAdjustment,AttendanceAdjustment.shift_id),(BangLuongChiTiet,BangLuongChiTiet.maca)]:
            protected.update(row[0] for row in db.session.query(column).filter(column.in_(ids)).distinct())
    plan=[]
    for branch in branches:
        people=NhanVien.query.join(BranchMembership,BranchMembership.staff_id==NhanVien.manv).filter(
            BranchMembership.branch_id==branch.id,NhanVien.trangthai.is_(True),NhanVien.role.in_(['staff','letan','manager','admin'])).all()
        eligible={person.manv:person for person in people}
        for day in days:attendance.ensure_unlocked(branch.id,day)
        existing=[s for s in shifts if s.branch_id==branch.id]
        missing=[day for day in days if not any(s.ngay==day and s.giobatdau==start_time and s.gioketthuc==end_time for s in existing)]
        added=[];removed=[]
        for shift in existing:
            assigned={person.manv for person in shift.nhanvien}
            extra=assigned-set(eligible);new=set(eligible)-assigned
            if (new or extra) and shift.maca in protected:
                raise attendance.OperationsError(f'Ca #{shift.maca} đã có dữ liệu công/lương; cần đối chiếu riêng trước khi đổi phân ca',409)
            added.extend((shift.maca,staff_id) for staff_id in sorted(new))
            removed.extend((shift.maca,staff_id) for staff_id in sorted(extra))
        row=dict(branch_id=branch.id,branch_name=branch.name,staff_ids=sorted(eligible),days=len(days),
                 existing_shifts=len(existing),new_shifts=len(missing),added_assignments=len(added)+len(missing)*len(eligible),
                 removed_cross_branch_assignments=len(removed),total_assignments=(len(existing)+len(missing))*len(eligible))
        plan.append((row,branch,eligible,existing,missing,added,removed))
    if apply:
        for row,branch,eligible,existing,missing,added,removed in plan:
            by_id={s.maca:s for s in existing}
            for shift_id,staff_id in removed:
                by_id[shift_id].nhanvien.remove(db.session.get(NhanVien,staff_id))
            for shift_id,staff_id in added:by_id[shift_id].nhanvien.append(eligible[staff_id])
            for day in missing:
                shift=CaLam(branch_id=branch.id,ngay=day,giobatdau=start_time,gioketthuc=end_time,sogio=duration,hesoluong=1)
                db.session.add(shift);db.session.flush()
                for person in eligible.values():shift.nhanvien.append(person)
                existing.append(shift)
            db.session.flush()
            for registration in DangKyCaLam.query.filter(DangKyCaLam.maca.in_([s.maca for s in existing]),DangKyCaLam.trangthai=='pending'):
                registration.trangthai='approved' if registration.manv in eligible else 'rejected'
            if row['new_shifts'] or row['added_assignments'] or row['removed_cross_branch_assignments']:
                attendance.audit(actor,branch.id,'shift_bulk_scheduled',branch,None,
                    dict(**row,from_date=start_date.isoformat(),to_date=end_date.isoformat(),start_time=str(start_time),end_time=str(end_time)),
                    'Tạo đủ ca hằng ngày và phân toàn bộ nhân viên đang hoạt động theo cơ sở theo yêu cầu chủ spa')
    return [item[0] for item in plan]
