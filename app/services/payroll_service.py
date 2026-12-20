"""Reviewed minutes -> frozen payroll; commission reversals go to the next period."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from flask import current_app
from sqlalchemy import and_, or_, false, func

from ..extensions import db
from ..models import CaLam, NhanVien, CommissionEntry, nhanvien_calam, Luong, LichHen
from ..operations_models import (AttendanceSession, AttendanceAdjustment, AttendancePeriod,
    PayrollPeriod, PayrollLine, PayrollAdjustment, PayrollCommissionClaim, PayrollCommissionDelta,
    BranchMembership, Branch, OperationsAudit, SupportShift)
from . import attendance_service as att, commission_service, branch_scope


def money(value):
    try:
        number = Decimal(str(value))
    except Exception:
        raise att.OperationsError('Số tiền không hợp lệ')
    if not number.is_finite() or abs(number) > 1000000000:
        raise att.OperationsError('Số tiền phải hữu hạn và không quá 1 tỷ đồng')
    return number.quantize(Decimal('1'), rounding=ROUND_HALF_UP)


def active_branch_count(staff_id):
    return BranchMembership.query.join(Branch, Branch.id == BranchMembership.branch_id).filter(
        BranchMembership.staff_id == staff_id, Branch.active.is_(True)).count()


def parse_date(value):
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        raise att.OperationsError('Ngày phải theo YYYY-MM-DD')


def period_data(period):
    return dict(id=period.id, branch_id=period.branch_id, from_date=period.from_date.isoformat(),
        to_date=period.to_date.isoformat(), status=period.status,
        locked_at=att.iso(period.locked_at), **({'version': period.version,
        'policy_snapshot': period.policy_snapshot} if isinstance(period, PayrollPeriod) else {}))


def line_data(line, include_snapshot=True):
    staff = db.session.get(NhanVien, line.staff_id)
    period = db.session.get(PayrollPeriod, line.period_id)
    result = dict(id=line.id, staff_id=line.staff_id, staff_name=staff.hoten if staff else '',
        period_id=line.period_id, from_date=period.from_date.isoformat(), to_date=period.to_date.isoformat(),
        status=period.status, paid_minutes=line.paid_minutes,
        **{key: str(getattr(line, key)) for key in ('base', 'overtime', 'commission', 'allowance', 'deduction', 'net')})
    if include_snapshot:
        result['source_snapshot'] = line.source_snapshot
    return result


def published_line_data(line):
    period = db.session.get(PayrollPeriod, line.period_id)
    if period.status == 'LOCKED':
        return line_data(line)
    archived = OperationsAudit.query.filter_by(entity_type='payroll_period', entity_id=period.id,
        action='payroll_reopen').order_by(OperationsAudit.id.desc()).first()
    for snapshot in (archived.before.get('lines', []) if archived and archived.before else []):
        if snapshot['id'] == line.id:
            return dict(snapshot, adjusting=True)
    raise att.OperationsError('Phiếu lương chưa được chốt', 403)


def archived_payslip_ids(staff_id):
    """Only lines actually published before reopening are visible while adjusting."""
    archives = OperationsAudit.query.join(PayrollPeriod, PayrollPeriod.id == OperationsAudit.entity_id).join(
        PayrollLine, PayrollLine.period_id == PayrollPeriod.id).filter(
        PayrollLine.staff_id == staff_id, PayrollPeriod.status != 'LOCKED',
        OperationsAudit.entity_type == 'payroll_period', OperationsAudit.action == 'payroll_reopen').order_by(
        OperationsAudit.id.desc())
    seen, ids = set(), []
    for archive in archives:
        if archive.entity_id in seen:
            continue
        seen.add(archive.entity_id)
        ids.extend(line['id'] for line in (archive.before or {}).get('lines', []) if line['staff_id'] == staff_id)
    return ids


def legacy_salary_query(actor):
    query = Luong.query.filter_by(manv=actor.manv)
    if current_app.config.get('PAYROLL_V2_ENABLED'):
        cutover = current_app.config.get('PAYROLL_V2_CUTOVER_DATE')
        if not cutover:
            return query.filter(false())
        date = parse_date(cutover)
        # Exclude the entire overlapping month; its aggregate cannot safely be split.
        query = query.filter(or_(Luong.nam < date.year,
            and_(Luong.nam == date.year, Luong.thang < date.month)))
    return query.order_by(Luong.nam.desc(), Luong.thang.desc())


def create_attendance_period(actor, data):
    branch_id = att.integer(data.get('branch_id'), 'Mã cơ sở', 1)
    att.require_branch(actor, branch_id, True)
    att.lock_branch(branch_id)
    start, end = parse_date(data.get('from_date')), parse_date(data.get('to_date'))
    if end < start or (end - start).days > 62:
        raise att.OperationsError('Kỳ công phải từ 1 đến 63 ngày')
    overlaps = AttendancePeriod.query.filter(AttendancePeriod.branch_id == branch_id,
        AttendancePeriod.from_date <= end, AttendancePeriod.to_date >= start).first()
    if overlaps:
        if overlaps.from_date == start and overlaps.to_date == end:
            return overlaps
        raise att.OperationsError('Kỳ công trùng với kỳ đã có', 409)
    period = AttendancePeriod(branch_id=branch_id, from_date=start, to_date=end)
    db.session.add(period)
    db.session.flush()
    att.audit(actor, branch_id, 'attendance_period_created', period, None, period_data(period), 'Tạo kỳ công')
    return period


def _home_shifts(period):
    return db.session.query(SupportShift.shift_id).filter(SupportShift.home_id == period.branch_id,
        SupportShift.work_date.between(period.from_date, period.to_date), SupportShift.shift_id.isnot(None))


def _payable_sessions(period):
    # The host reviews the hours. Only the home payroll pays them.
    shifts = SupportShift.query.filter(SupportShift.work_date.between(period.from_date, period.to_date),
        SupportShift.shift_id.isnot(None), or_(SupportShift.home_id == period.branch_id,
                                              SupportShift.branch_id == period.branch_id)).all()
    support = {s.shift_id: s for s in shifts}
    sessions = AttendanceSession.query.filter(
        or_(AttendanceSession.branch_id == period.branch_id, AttendanceSession.shift_id.in_(_home_shifts(period))),
        AttendanceSession.work_date.between(period.from_date, period.to_date),
        AttendanceSession.approval_status.in_(['APPROVED', 'LOCKED'])).all()
    grouped = defaultdict(list)
    for session in sessions:
        row = support.get(session.shift_id)
        if not row or row.home_id == period.branch_id:
            grouped[session.staff_id].append(session)
    return grouped, support


def _work_snapshot(rows, support):
    details = []
    total = 0
    for session in rows:
        item = att.session_data(session)
        row = support.get(session.shift_id)
        if row:
            amount = row.allowance if session.paid_minutes or session.overtime_minutes else 0
            item.update(support_branch=db.session.get(Branch, row.branch_id).name, support_allowance=amount)
            total += amount
        details.append(item)
    return dict(attendance=details, support_allowance=total)


def _commission_sources(period):
    entries = CommissionEntry.query.filter(
        CommissionEntry.earned_at >= datetime.combine(period.from_date, datetime.min.time()),
        CommissionEntry.earned_at < datetime.combine(period.to_date + timedelta(days=1), datetime.min.time()),
        CommissionEntry.status == 'active').order_by(CommissionEntry.id)
    if att.simple_mode():
        return entries.filter(CommissionEntry.manv.in_(db.session.query(NhanVien.manv).filter(
            NhanVien.role.in_(['staff', 'letan', 'manager', 'admin'])))).all()
    # Use the home recorded on the support date even after a permanent transfer.
    members = db.session.query(BranchMembership.staff_id).filter_by(branch_id=period.branch_id)
    return entries.join(LichHen, LichHen.malh == CommissionEntry.malh).outerjoin(
        SupportShift, branch_scope.support_match(CommissionEntry.manv)).filter(or_(
        SupportShift.home_id == period.branch_id,
        and_(SupportShift.id.is_(None), CommissionEntry.manv.in_(members)))).all()


def branch_commissions(period):
    """Current expense at the service site, separate from the frozen payslips."""
    totals = db.session.query(NhanVien.hoten, func.sum(CommissionEntry.amount)).select_from(
        CommissionEntry).join(LichHen, CommissionEntry.malh == LichHen.malh).join(
        NhanVien, CommissionEntry.manv == NhanVien.manv).filter(
        LichHen.branch_id == period.branch_id, CommissionEntry.status == 'active',
        CommissionEntry.earned_at >= datetime.combine(period.from_date, datetime.min.time()),
        CommissionEntry.earned_at < datetime.combine(period.to_date + timedelta(days=1), datetime.min.time())
    ).group_by(NhanVien.manv, NhanVien.hoten).order_by(NhanVien.hoten)
    return [dict(name=name, amount=str(amount)) for name, amount in totals]


def attendance_readiness(actor, period):
    att.require_branch(actor, period.branch_id, True)
    home_shifts = _home_shifts(period)
    sessions = AttendanceSession.query.filter(or_(AttendanceSession.branch_id == period.branch_id,
        AttendanceSession.shift_id.in_(home_shifts)),
        AttendanceSession.work_date.between(period.from_date, period.to_date)).all()
    missing = 0
    if not att.simple_mode():
        shifts = att.shifts_in_branches(CaLam.query, [period.branch_id]).filter(
            CaLam.ngay.between(period.from_date, period.to_date)).all()
        expected = {(staff.manv, shift.maca) for shift in shifts for staff in shift.nhanvien}
        expected.update(db.session.query(SupportShift.staff_id, SupportShift.shift_id).filter(
            SupportShift.shift_id.in_(home_shifts)).all())
        resolved = {(session.staff_id, session.shift_id) for session in sessions}
        missing = len(expected - resolved)
    pending = AttendanceAdjustment.query.join(CaLam, AttendanceAdjustment.shift_id == CaLam.maca).filter(
        or_(AttendanceAdjustment.branch_id == period.branch_id, AttendanceAdjustment.shift_id.in_(home_shifts)),
        AttendanceAdjustment.status == 'PENDING',
        CaLam.ngay.between(period.from_date, period.to_date)).count()
    opened = sum(session.approval_status == 'OPEN' for session in sessions)
    submitted = sum(session.approval_status == 'SUBMITTED' for session in sessions)
    own = any(session.staff_id == actor.manv for session in sessions)
    ended = period.to_date < att.now_utc().astimezone(att.LOCAL).date()
    return dict(sessions=len(sessions), open=opened, submitted=submitted,
        approved=sum(session.approval_status in {'APPROVED', 'LOCKED'} for session in sessions),
        rejected=sum(session.approval_status == 'REJECTED' for session in sessions),
        missing=missing, pending_requests=pending, ended=ended, requires_other_manager=own,
        can_lock=ended and not (opened or submitted or missing or pending or own))


def lock_attendance_period(actor, period, reason):
    att.require_branch(actor, period.branch_id, True)
    att.lock_branch(period.branch_id)
    db.session.refresh(period)
    if period.status == 'LOCKED':
        return period
    readiness = attendance_readiness(actor, period)
    if not readiness['ended']:
        raise att.OperationsError('Chỉ khóa kỳ công sau ngày kết thúc', 409)
    sessions = AttendanceSession.query.filter(AttendanceSession.branch_id == period.branch_id,
        AttendanceSession.work_date.between(period.from_date, period.to_date)).all()
    if readiness['open'] or readiness['submitted'] or readiness['missing']:
        raise att.OperationsError(f"Còn {readiness['open']} phiên chưa chấm ra, {readiness['submitted']} phiên chờ duyệt công, "
            f"{readiness['missing']} ca thiếu công. Mở Bảng công để xử lý trước khi khóa", 409, 'unresolved_attendance')
    if readiness['pending_requests']:
        raise att.OperationsError(f"Còn {readiness['pending_requests']} yêu cầu chấm công chưa xử lý", 409)
    if readiness['requires_other_manager']:
        raise att.OperationsError('Kỳ chứa công của bạn; cần quản lý khác khóa', 403)
    before = period_data(period)
    for session in sessions:
        if session.approval_status == 'APPROVED':
            session.approval_status = 'LOCKED'
    period.status, period.locked_by, period.locked_at = 'LOCKED', actor.manv, att.now_utc()
    db.session.flush()
    att.audit(actor, period.branch_id, 'attendance_period_locked', period, before, period_data(period), att.reason_text(reason))
    return period


def income_summary(actor, start, end):
    if end < start:
        raise att.OperationsError('Ngày kết thúc phải từ ngày bắt đầu trở đi')
    sessions = AttendanceSession.query.filter(AttendanceSession.staff_id == actor.manv,
        AttendanceSession.work_date.between(start, end)).all()
    completed = [session for session in sessions if session.actual_end is not None]
    pending = [session for session in completed if session.approval_status == 'SUBMITTED']
    approved = [session for session in completed if session.approval_status in {'APPROVED', 'LOCKED'}]
    pending_estimate = sum((Decimal(session.worked_minutes) / 60 * session.hourly_rate * session.shift_multiplier
        for session in pending), Decimal(0)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    approved_earnings = sum((sum(amounts(session)) for session in approved), Decimal(0))
    return dict(from_date=start.isoformat(), to_date=end.isoformat(),
        worked_minutes=sum(session.worked_minutes for session in completed),
        pending_minutes=sum(session.worked_minutes for session in pending),
        approved_minutes=sum(session.paid_minutes for session in approved),
        approved_overtime_minutes=sum(session.overtime_minutes for session in approved),
        pending_sessions=len(pending), open_sessions=sum(session.actual_end is None for session in sessions),
        pending_estimate=str(pending_estimate), approved_earnings=str(approved_earnings))


def amounts(session):
    """Vietnam weekday/rest/holiday overtime and separately reviewed night minutes.

    These are wage components before tax/insurance, not an automated HR compliance decision.
    Regular hours on holidays are reviewed through shift_multiplier (no holiday calendar inferred).
    """
    rate = Decimal(session.hourly_rate) / 60
    compensation = session.compensation or {}
    multiplier = {'weekday': Decimal('1.5'), 'rest_day': Decimal('2'), 'holiday': Decimal('3')}[compensation.get('day_kind', 'weekday')]
    night = compensation.get('night_minutes', 0)
    night_ot = compensation.get('night_overtime_minutes', 0)
    daytime = multiplier if compensation.get('day_kind', 'weekday') != 'weekday' or compensation.get('daytime_overtime') else Decimal('1')
    night_ot_multiplier = multiplier + Decimal('.3') + Decimal('.2') * daytime
    base = rate * Decimal(session.paid_minutes) * session.shift_multiplier + rate * night * Decimal('.3')
    overtime = rate * (Decimal(session.overtime_minutes - night_ot) * multiplier + Decimal(night_ot) * night_ot_multiplier)
    return money(base), money(overtime)


def build_payroll(actor, attendance_period, monthly=False):
    att.require_branch(actor, attendance_period.branch_id, True)
    att.lock_branch(attendance_period.branch_id)
    db.session.refresh(attendance_period)
    if attendance_period.status != 'LOCKED' and not monthly:
        raise att.OperationsError('Phải khóa kỳ công trước khi tạo bảng lương', 409)
    cutover = current_app.config.get('PAYROLL_V2_CUTOVER_DATE')
    if not cutover or attendance_period.from_date < parse_date(cutover):
        raise att.OperationsError('Cần ngày chuyển bảng lương mới; kỳ phải bắt đầu sau phần đã trả bằng hệ thống cũ', 409, 'cutover_required')
    existing = PayrollPeriod.query.filter_by(attendance_period_id=attendance_period.id).first()
    if existing:
        return existing
    grouped, support = _payable_sessions(attendance_period)
    # Legacy commission timestamps are local Saigon. Claims serialize on the original row.
    entries = _commission_sources(attendance_period)
    commission_rows = defaultdict(list)
    deltas = defaultdict(list)
    for entry in entries:
        CommissionEntry.query.filter_by(id=entry.id).update({CommissionEntry.id: CommissionEntry.id}, synchronize_session=False)
        if db.session.get(PayrollCommissionClaim, entry.id):
            continue
        if not att.simple_mode() and active_branch_count(entry.manv) != 1:
            raise att.OperationsError('Hoa hồng nhân viên nhiều cơ sở chưa có phân bổ; cần đối soát riêng', 409, 'commission_branch_ambiguous')
        commission_rows[entry.manv].append(entry)
    # Reconcile previously paid commissions even if the source earned in an earlier month.
    claims = PayrollCommissionClaim.query.filter_by(branch_id=attendance_period.branch_id).order_by(PayrollCommissionClaim.commission_id).all()
    for claim in claims:
        entry = db.session.get(CommissionEntry, claim.commission_id)
        CommissionEntry.query.filter_by(id=entry.id).update({CommissionEntry.id: CommissionEntry.id}, synchronize_session=False)
        db.session.refresh(entry)
        old_line = db.session.get(PayrollLine, claim.line_id)
        old_period = db.session.get(PayrollPeriod, old_line.period_id)
        value = money(entry.amount) if entry.status == 'active' else Decimal(0)
        delta = value - claim.settled_amount
        if delta:
            if old_period.status != 'LOCKED':
                raise att.OperationsError('Hoa hồng thay đổi trong bảng lương chưa khóa; cần đối soát bản nháp trước', 409)
            deltas[entry.manv].append((claim, entry, delta))
    period = PayrollPeriod(attendance_period_id=attendance_period.id, branch_id=attendance_period.branch_id,
        from_date=attendance_period.from_date, to_date=attendance_period.to_date, created_by=actor.manv,
        policy_snapshot=dict(model='hourly-approved-v1', currency='VND', amount_type='before_tax_insurance',
            overtime_rates=dict(weekday='1.5', rest_day='2', holiday='3'), night_premium='.3', night_overtime_extra='.2'))
    db.session.add(period)
    db.session.flush()
    for staff_id in sorted(set(grouped) | set(commission_rows) | set(deltas)):
        rows = grouped[staff_id]
        base = sum((amounts(s)[0] for s in rows), Decimal(0))
        overtime = sum((amounts(s)[1] for s in rows), Decimal(0))
        commissions = commission_rows[staff_id]
        adjustments = deltas[staff_id]
        total_commission = sum((e.amount for e in commissions), Decimal(0)) + sum((d for _, _, d in adjustments), Decimal(0))
        work = _work_snapshot(rows, support)
        allowance = work['support_allowance']
        staff = db.session.get(NhanVien, staff_id)
        line = PayrollLine(period_id=period.id, staff_id=staff_id, paid_minutes=sum(s.paid_minutes for s in rows),
            base=base, overtime=overtime, commission=total_commission, allowance=allowance, deduction=0,
            net=base + overtime + total_commission + allowance,
            source_snapshot=dict(staff_name=staff.hoten, **work,
                commissions=[commission_service.serialize(e) for e in commissions],
                commission_deltas=[dict(**commission_service.location(e), commission_id=e.id, source_status=e.status, amount=str(d),
                    revision=c.revision + 1) for c, e, d in adjustments]))
        db.session.add(line)
        db.session.flush()
        for entry in commissions:
            db.session.add(PayrollCommissionClaim(commission_id=entry.id, line_id=line.id,
                branch_id=period.branch_id, settled_amount=entry.amount, revision=1))
        for claim, entry, delta in adjustments:
            claim.revision += 1
            claim.settled_amount += delta
            db.session.add(PayrollCommissionDelta(commission_id=entry.id, line_id=line.id,
                revision=claim.revision, amount=delta))
    db.session.flush()
    att.audit(actor, period.branch_id, 'payroll_created', period, None, period_data(period), 'Chụp bản công và hoa hồng')
    return period


def adjust_line(actor, line, data):
    period = db.session.get(PayrollPeriod, line.period_id)
    att.require_branch(actor, period.branch_id, True)
    att.lock_branch(period.branch_id)
    db.session.refresh(period)
    db.session.refresh(line)
    if period.status != 'DRAFT':
        raise att.OperationsError('Bảng lương đã duyệt/khóa; điều chỉnh ở kỳ sau', 409)
    if line.staff_id == actor.manv and actor.role != 'admin':
        raise att.OperationsError('Không được tự điều chỉnh lương của mình', 403)
    if data.get('version') != period.version:
        raise att.OperationsError('Bảng lương đã thay đổi, vui lòng tải lại', 409)
    allowance = money(data.get('allowance_delta', 0))
    deduction = money(data.get('deduction_delta', 0))
    reason = att.reason_text(data.get('reason'))
    if line.allowance + allowance < line.source_snapshot.get('support_allowance', 0):
        raise att.OperationsError('Không thể giảm phụ cấp tự động của ca hỗ trợ bằng điều chỉnh thủ công')
    if line.allowance + allowance < 0 or line.deduction + deduction < 0:
        raise att.OperationsError('Phụ cấp/khấu trừ không được âm')
    before = line_data(line, False)
    line.allowance += allowance
    line.deduction += deduction
    line.net = line.base + line.overtime + line.commission + line.allowance - line.deduction
    db.session.add(PayrollAdjustment(line_id=line.id, actor_id=actor.manv,
        allowance_delta=allowance, deduction_delta=deduction, reason=reason))
    period.version += 1
    db.session.flush()
    att.audit(actor, period.branch_id, 'payroll_adjusted', line, before, line_data(line, False), reason)
    return line


def transition(actor, period, data, action):
    att.require_branch(actor, period.branch_id, True)
    att.lock_branch(period.branch_id)
    db.session.refresh(period)
    if data.get('version') != period.version:
        raise att.OperationsError('Bảng lương đã thay đổi, vui lòng tải lại', 409)
    expected = 'DRAFT' if action == 'approve' else 'APPROVED'
    if period.status != expected:
        raise att.OperationsError('Trạng thái kỳ lương không phù hợp', 409)
    lines = PayrollLine.query.filter_by(period_id=period.id).all()
    if action == 'approve' and commission_warnings(period):
        raise att.OperationsError('Hoa hồng nguồn đã thay đổi; đối soát lại bản nháp trước khi duyệt', 409, 'commission_changed')
    if any(line.staff_id == actor.manv for line in lines):
        raise att.OperationsError('Kỳ chứa lương của bạn; cần người khác duyệt', 403)
    if action == 'approve' and period.created_by == actor.manv:
        raise att.OperationsError('Cần người khác kiểm tra và duyệt bảng lương đã tạo', 403)
    before = period_data(period)
    period.status = 'APPROVED' if action == 'approve' else 'LOCKED'
    if action == 'approve':
        period.approved_by = actor.manv
    else:
        period.locked_at = att.now_utc()
    db.session.flush()
    att.audit(actor, period.branch_id, 'payroll_' + action, period, before, period_data(period), att.reason_text(data.get('reason')))
    return period


def commission_warnings(period):
    line_ids = [line.id for line in PayrollLine.query.filter_by(period_id=period.id)]
    ids = {claim.commission_id for claim in PayrollCommissionClaim.query.filter(PayrollCommissionClaim.line_id.in_(line_ids))}
    ids.update(delta.commission_id for delta in PayrollCommissionDelta.query.filter(PayrollCommissionDelta.line_id.in_(line_ids)))
    result = []
    for source_id in sorted(ids):
        entry = db.session.get(CommissionEntry, source_id)
        claim = db.session.get(PayrollCommissionClaim, source_id)
        current = money(entry.amount) if entry.status == 'active' else Decimal(0)
        if current != claim.settled_amount:
            result.append(dict(commission_id=source_id, staff_id=entry.manv,
                snapshot_amount=str(claim.settled_amount), current_amount=str(current)))
    return result


def reconcile_draft(actor, period, data):
    att.require_branch(actor, period.branch_id, True)
    att.lock_branch(period.branch_id)
    db.session.refresh(period)
    if period.status != 'DRAFT' or data.get('version') != period.version:
        raise att.OperationsError('Chỉ đối soát bản nháp hiện tại; vui lòng tải lại', 409)
    reason = att.reason_text(data.get('reason'))
    changes = commission_warnings(period)
    for change in changes:
        entry = db.session.get(CommissionEntry, change['commission_id'])
        CommissionEntry.query.filter_by(id=entry.id).update({CommissionEntry.id: CommissionEntry.id}, synchronize_session=False)
        db.session.refresh(entry)
        claim = db.session.get(PayrollCommissionClaim, entry.id)
        current = money(entry.amount) if entry.status == 'active' else Decimal(0)
        delta = current - claim.settled_amount
        if not delta:
            continue
        line = PayrollLine.query.filter_by(period_id=period.id, staff_id=entry.manv).first()
        before = line_data(line, False)
        claim.revision += 1
        claim.settled_amount = current
        line.commission += delta
        line.net += delta
        line.source_snapshot = dict(line.source_snapshot, commission_deltas=[
            *line.source_snapshot['commission_deltas'], dict(**commission_service.location(entry), commission_id=entry.id, source_status=entry.status,
                amount=str(delta), revision=claim.revision)])
        db.session.add(PayrollCommissionDelta(commission_id=entry.id, line_id=line.id, revision=claim.revision, amount=delta))
        att.audit(actor, period.branch_id, 'payroll_commission_reconciled', line, before, line_data(line, False), reason)
    if changes:
        period.version += 1
    db.session.flush()
    return period


def monthly_attendance_period(actor, branch_id, start, end):
    """Expand one editable payroll in place, preserving lines, claims and audit IDs."""
    branch_id = att.integer(branch_id, 'Mã cơ sở', 1)
    att.require_branch(actor, branch_id, True)
    att.lock_branch(branch_id)
    overlaps = AttendancePeriod.query.filter(AttendancePeriod.branch_id == branch_id,
        AttendancePeriod.from_date <= end, AttendancePeriod.to_date >= start).order_by(AttendancePeriod.from_date).all()
    if not overlaps:
        return create_attendance_period(actor, dict(branch_id=branch_id, from_date=str(start), to_date=str(end)))
    if len(overlaps) == 1 and overlaps[0].from_date == start and overlaps[0].to_date == end:
        return overlaps[0]
    payrolls = PayrollPeriod.query.filter(PayrollPeriod.attendance_period_id.in_([p.id for p in overlaps])).all()
    for period in overlaps:
        if period.from_date < start or period.to_date > end:
            raise att.OperationsError('Kỳ công giao sang tháng khác; cần đối soát khoảng ngày trước khi tính lương tháng', 409)
    for period in payrolls:
        if period.status != 'DRAFT':
            raise att.OperationsError(
                f'Bảng lương {period.from_date} → {period.to_date} đã duyệt/chốt. '
                'Quản trị viên cần mở lại bảng lương rồi bấm Tính lương cho cả tháng để tránh tính trùng.',
                409, 'payroll_overlap_locked')
    if len(payrolls) > 1:
        raise att.OperationsError('Tháng có nhiều bảng lương riêng; cần đối soát các bảng lương trước khi gộp tháng', 409)
    if any(p.status != 'DRAFT' for p in overlaps):
        raise att.OperationsError('Kỳ công đã khóa; cần mở lại bảng lương liên quan trước khi tính cả tháng', 409)
    if PayrollPeriod.query.filter(PayrollPeriod.branch_id == branch_id, PayrollPeriod.from_date > end).first():
        raise att.OperationsError('Đã có kỳ lương sau tháng này; cần đối soát lịch sử trước khi gộp tháng', 409)
    payroll = payrolls[0] if payrolls else None
    attendance = next(p for p in overlaps if p.id == payroll.attendance_period_id) if payroll else overlaps[0]
    before = period_data(attendance)
    # Only remove empty draft period containers; sessions are linked by date, not period ID.
    for other in overlaps:
        if other.id != attendance.id:
            att.audit(actor, branch_id, 'attendance_period_merged', other, period_data(other),
                dict(attendance_period_id=attendance.id), 'Gộp kỳ công nháp vào tháng')
            db.session.delete(other)
    db.session.flush()
    attendance.from_date, attendance.to_date = start, end
    if payroll:
        prior = period_data(payroll)
        payroll.from_date, payroll.to_date = start, end
        payroll.version += 1
        att.audit(actor, branch_id, 'payroll_expanded', payroll, prior, period_data(payroll), 'Chuyển bản nháp sang cả tháng')
    db.session.flush()
    att.audit(actor, branch_id, 'attendance_period_expanded', attendance, before, period_data(attendance), 'Chuyển kỳ công sang cả tháng')
    return attendance


def monthly_payroll(actor, data):
    """Open or recalculate one monthly draft using existing period/claim models."""
    import calendar
    try:
        start = date.fromisoformat(str(data.get('month')) + '-01')
    except ValueError:
        raise att.OperationsError('Chọn tháng theo YYYY-MM')
    end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
    attendance = monthly_attendance_period(actor, data.get('branch_id'), start, end)
    if (not PayrollPeriod.query.filter_by(attendance_period_id=attendance.id).first()
            and PayrollPeriod.query.filter(PayrollPeriod.branch_id == attendance.branch_id, PayrollPeriod.from_date > end).first()):
        raise att.OperationsError('Đã có kỳ lương sau tháng này; cần đối soát lịch sử trước khi tạo kỳ trước đó', 409)
    period = build_payroll(actor, attendance, monthly=True)
    if period.status != 'DRAFT':
        return period
    reconcile_draft(actor, period, dict(version=period.version, reason='Tính lại bảng lương tháng'))
    grouped, support = _payable_sessions(period)
    lines = {line.staff_id: line for line in PayrollLine.query.filter_by(period_id=period.id)}
    new_entries = [e for e in _commission_sources(period) if not db.session.get(PayrollCommissionClaim, e.id)]
    carry = []
    for claim in PayrollCommissionClaim.query.filter_by(branch_id=period.branch_id).order_by(PayrollCommissionClaim.commission_id):
        origin = db.session.get(PayrollLine, claim.line_id)
        if origin.period_id == period.id:
            continue
        entry = db.session.get(CommissionEntry, claim.commission_id)
        CommissionEntry.query.filter_by(id=entry.id).update({CommissionEntry.id: CommissionEntry.id}, synchronize_session=False)
        db.session.refresh(entry)
        value = money(entry.amount) if entry.status == 'active' else Decimal(0)
        delta = value - claim.settled_amount
        if not delta:
            continue
        prior = db.session.get(PayrollPeriod, origin.period_id)
        if prior.status != 'LOCKED' or prior.to_date >= period.from_date:
            raise att.OperationsError('Cần đối soát kỳ lương trước trước khi tính chênh lệch hoa hồng', 409)
        carry.append((claim, entry, delta))
    for staff_id in sorted(set(lines) | set(grouped) | {e.manv for e in new_entries} | {e.manv for _, e, _ in carry}):
        rows = grouped[staff_id]
        line = lines.get(staff_id)
        if not line:
            staff = db.session.get(NhanVien, staff_id)
            line = PayrollLine(period_id=period.id, staff_id=staff_id, paid_minutes=0, base=0, overtime=0,
                commission=0, allowance=0, deduction=0, net=0, source_snapshot=dict(staff_name=staff.hoten, attendance=[], commissions=[], commission_deltas=[]))
            db.session.add(line); db.session.flush()
        line.base = sum((amounts(s)[0] for s in rows), Decimal(0))
        line.overtime = sum((amounts(s)[1] for s in rows), Decimal(0))
        line.paid_minutes = sum(s.paid_minutes for s in rows)
        added = [e for e in new_entries if e.manv == staff_id]
        corrections = [row for row in carry if row[1].manv == staff_id]
        for entry in added:
            if not att.simple_mode() and active_branch_count(staff_id) != 1:
                raise att.OperationsError('Hoa hồng nhân viên nhiều cơ sở cần đối soát riêng', 409)
            db.session.add(PayrollCommissionClaim(commission_id=entry.id, line_id=line.id, branch_id=period.branch_id, settled_amount=entry.amount, revision=1))
            line.commission += entry.amount
        for claim, entry, delta in corrections:
            claim.revision += 1
            claim.settled_amount += delta
            line.commission += delta
            db.session.add(PayrollCommissionDelta(commission_id=entry.id, line_id=line.id, revision=claim.revision, amount=delta))
        work = _work_snapshot(rows, support)
        line.allowance += work['support_allowance'] - line.source_snapshot.get('support_allowance', 0)
        line.source_snapshot = dict(line.source_snapshot, **work,
            commissions=[*line.source_snapshot['commissions'], *[commission_service.serialize(e) for e in added]],
            commission_deltas=[*line.source_snapshot['commission_deltas'], *[dict(**commission_service.location(e), commission_id=e.id, source_status=e.status,
                amount=str(delta), revision=c.revision) for c,e,delta in corrections]])
        line.net = line.base + line.overtime + line.commission + line.allowance - line.deduction
    period.version += 1
    db.session.flush()
    att.audit(actor, period.branch_id, 'payroll_recalculated', period, None, period_data(period), 'Tính lại bảng lương tháng, giữ điều chỉnh thủ công')
    return period


def monthly_transition(actor, period, data, action):
    att.require_branch(actor, period.branch_id, True)
    att.lock_branch(period.branch_id)
    db.session.refresh(period)
    if data.get('version') != period.version:
        raise att.OperationsError('Bảng lương đã thay đổi; tải lại trước khi tiếp tục', 409)
    reason = att.reason_text(data.get('reason'))
    attendance = db.session.get(AttendancePeriod, period.attendance_period_id)
    before = dict(**period_data(period), lines=[line_data(l) for l in PayrollLine.query.filter_by(period_id=period.id)])
    if action == 'reopen':
        if actor.role != 'admin':
            raise att.OperationsError('Chỉ quản trị viên được mở lại bảng lương', 403)
        if period.status != 'LOCKED':
            raise att.OperationsError('Chỉ mở lại bảng lương đã chốt', 409)
        if PayrollPeriod.query.filter(PayrollPeriod.branch_id == period.branch_id, PayrollPeriod.from_date > period.to_date).first():
            raise att.OperationsError('Đã có kỳ lương tiếp theo; cần đối soát kỳ sau trước khi mở lại để giữ đúng hoa hồng', 409)
        for session in AttendanceSession.query.filter(AttendanceSession.branch_id == period.branch_id,
                AttendanceSession.work_date.between(period.from_date, period.to_date), AttendanceSession.approval_status == 'LOCKED'):
            session.approval_status = 'APPROVED'
        attendance.status, attendance.locked_at, attendance.locked_by = 'DRAFT', None, None
        period.status, period.locked_at, period.approved_by = 'DRAFT', None, None
    else:
        if period.status not in {'DRAFT', 'APPROVED'}:
            raise att.OperationsError('Bảng lương đã chốt', 409)
        readiness = attendance_readiness(actor, attendance)
        if not readiness['ended'] or any(readiness[k] for k in ['open', 'submitted', 'missing', 'pending_requests']):
            raise att.OperationsError('Tháng chưa kết thúc hoặc còn công chưa xử lý. Mở Bảng công để kiểm tra.', 409, 'unresolved_attendance')
        if actor.role != 'admin' and readiness['requires_other_manager']:
            raise att.OperationsError('Quản trị viên cần chốt kỳ có công của người thực hiện', 403)
        # Refresh all source amounts in the same branch transaction before freezing.
        import calendar
        if (period.status == 'DRAFT' and period.from_date.day == 1
                and period.to_date == period.from_date.replace(day=calendar.monthrange(period.from_date.year, period.from_date.month)[1])):
            period = monthly_payroll(actor, dict(month=period.from_date.strftime('%Y-%m'), branch_id=period.branch_id))
        if commission_warnings(period):
            raise att.OperationsError('Hoa hồng nguồn thay đổi; cần tính lại trước khi chốt', 409)
        for session in AttendanceSession.query.filter(AttendanceSession.branch_id == period.branch_id,
                AttendanceSession.work_date.between(period.from_date, period.to_date), AttendanceSession.approval_status == 'APPROVED'):
            session.approval_status = 'LOCKED'
        attendance.status, attendance.locked_at, attendance.locked_by = 'LOCKED', att.now_utc(), actor.manv
        period.status, period.locked_at, period.approved_by = 'LOCKED', att.now_utc(), actor.manv
    period.version += 1
    db.session.flush()
    after = dict(**period_data(period), lines=[line_data(l) for l in PayrollLine.query.filter_by(period_id=period.id)])
    att.audit(actor, period.branch_id, 'payroll_' + action, period, before, after, reason)
    return period
