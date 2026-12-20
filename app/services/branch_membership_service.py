"""Assign a staff member to one branch; manager access follows the account role."""
from ..extensions import db
from ..models import NhanVien
from ..operations_models import BranchMembership, SupportShift
from . import attendance_service as attendance


def assign_staff(actor, branch_id, staff_ids, reason, *, allow_inactive=False):
    ids = sorted(set(staff_ids))
    # All assignment paths lock the same staff rows first, in a stable order.
    for staff_id in ids:
        count = NhanVien.query.filter_by(manv=staff_id).update({NhanVien.manv: NhanVien.manv}, synchronize_session=False)
        if not count:
            raise attendance.OperationsError('Có nhân viên không tồn tại', 400)
    staff = NhanVien.query.filter(NhanVien.manv.in_(ids)).populate_existing().all() if ids else []
    if any((not item.trangthai and not allow_inactive) or item.role not in {'staff', 'letan', 'manager', 'admin'} for item in staff):
        raise attendance.OperationsError('Có nhân viên đã ngừng hoạt động hoặc vai trò không hợp lệ', 400)
    memberships = BranchMembership.query.filter(BranchMembership.staff_id.in_(ids)).all() if ids else []
    branch_ids = sorted({branch_id, *(row.branch_id for row in memberships)})
    branches = {key: attendance.lock_branch(key) for key in branch_ids if key == branch_id or _active(key)}
    target = branches[branch_id]
    now = attendance.now_utc().astimezone(attendance.LOCAL)
    if SupportShift.query.filter(SupportShift.staff_id.in_(ids), SupportShift.shift_id.isnot(None),
            SupportShift.home_id != branch_id, db.or_(SupportShift.work_date > now.date(),
                db.and_(SupportShift.work_date == now.date(), SupportShift.end_time > now.time()))).first():
        raise attendance.OperationsError('Cần hoàn tất hoặc hủy ca hỗ trợ trước khi chuyển cơ sở chính', 409)
    moved, added = [], []
    for person in staff:
        previous = [row for row in memberships if row.staff_id == person.manv]
        before = [dict(branch_id=row.branch_id, can_manage=row.can_manage) for row in previous]
        current = next((row for row in previous if row.branch_id == branch_id), None)
        if any(row.branch_id != branch_id for row in previous):
            moved.append(person.manv)
        for row in previous:
            if row.branch_id != branch_id:
                db.session.delete(row)
        if current is None:
            current = BranchMembership(branch_id=branch_id, staff_id=person.manv)
            db.session.add(current)
            added.append(person.manv)
        current.can_manage = person.role == 'manager'
        attendance.audit(actor, branch_id, 'branch_member_set', target, dict(memberships=before),
            dict(staff_id=person.manv, branch_id=branch_id, can_manage=current.can_manage), reason)
    db.session.flush()
    attendance.audit(actor, branch_id, 'branch_members_added', target, None,
        dict(staff_ids=ids, added_staff_ids=added, moved_staff_ids=moved, management='by_role'), reason)
    return dict(assigned=len(ids), added=len(added), moved=len(moved))


def _active(branch_id):
    from ..operations_models import Branch
    branch = db.session.get(Branch, branch_id)
    return bool(branch and branch.active)


def reconciliation_plan():
    """Resolve legacy duplicates from explicit assignment history, never by branch id."""
    from ..operations_models import Branch, OperationsAudit
    active = {row.id for row in Branch.query.filter_by(active=True)}
    memberships = BranchMembership.query.order_by(BranchMembership.staff_id, BranchMembership.branch_id).all()
    assignments = {}
    for event in OperationsAudit.query.filter(OperationsAudit.action.in_(['branch_member_set', 'branch_members_added'])).order_by(OperationsAudit.id.desc()):
        if event.branch_id not in active or not isinstance(event.after, dict):
            continue
        ids = event.after.get('staff_ids', []) if event.action == 'branch_members_added' else [event.after.get('staff_id')]
        for staff_id in ids:
            if type(staff_id) is int:
                assignments.setdefault(staff_id, (event.branch_id, event.id))
    plan = []
    for staff_id in sorted({row.staff_id for row in memberships}):
        rows = [row for row in memberships if row.staff_id == staff_id]
        current = {row.branch_id for row in rows if row.branch_id in active}
        evidence = assignments.get(staff_id)
        if len(current) > 1 and (evidence is None or evidence[0] not in current):
            raise attendance.OperationsError(f'Chưa xác định được cơ sở được phân gần nhất cho nhân viên #{staff_id}')
        target = evidence[0] if len(current) > 1 else next(iter(current), None)
        person = db.session.get(NhanVien, staff_id)
        if len(rows) != (1 if target else 0) or any(row.can_manage != (person.role == 'manager') for row in rows):
            plan.append(dict(staff_id=staff_id, previous_branch_ids=[row.branch_id for row in rows],
                branch_id=target, assignment_audit_id=evidence[1] if evidence else None))
    return plan
