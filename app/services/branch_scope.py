"""Shared branch selection, attribution and authorization for business screens."""
import re
from sqlalchemy import and_, or_, true, func, cast, Time
from flask import g, has_request_context, request
from werkzeug.exceptions import HTTPException
from ..extensions import db
from ..operations_models import Branch, BranchMembership, SupportShift
from . import attendance_service as attendance


class BranchError(HTTPException):
    code = 400

    def __init__(self, message, status=400):
        super().__init__(description=message)
        self.code = status


def actor():
    user = getattr(g, 'current_user', None) if has_request_context() else None
    return user if user is not None and hasattr(user, 'manv') else None


def allowed(user=None, manage=None):
    user = user or actor()
    if user is None:
        return None
    if manage is None:
        manage = user.role == 'manager'
    return attendance.allowed_branches(user, manage)


def selected(raw=None, user=None, manage=None):
    if raw is None and has_request_context():
        raw = request.args.get('branch_id')
    if raw in (None, ''):
        return None
    user = user or actor()
    if raw == 'unassigned':
        if user is not None and user.role != 'admin':
            raise BranchError('Chỉ admin được xem dữ liệu chưa gắn cơ sở.', 403)
        return 0
    if isinstance(raw, bool) or not re.fullmatch(r'[1-9]\d*', str(raw)):
        raise BranchError('Cơ sở không hợp lệ.')
    branch_id = int(raw)
    branch = db.session.get(Branch, branch_id)
    if not branch or not branch.active:
        raise BranchError('Cơ sở không tồn tại hoặc đã ngừng hoạt động.')
    ids = allowed(user, manage)
    if ids is not None and branch_id not in ids:
        raise BranchError('Bạn không có quyền tại cơ sở này.', 403)
    return branch_id


def scope(query, column, raw=None, user=None, manage=None):
    return query.filter(clause(column, raw, user, manage))


def clause(column, raw=None, user=None, manage=None):
    user = user or actor()
    branch_id = selected(raw, user, manage)
    conditions = []
    if user is not None and user.role != 'admin' and Branch.query.filter_by(active=True).first():
        conditions.append(column.in_(allowed(user, manage)))
    if branch_id is not None:
        conditions.append(column == branch_id if branch_id else column.is_(None))
    return and_(*conditions) if conditions else true()


def support_match(staff_id):
    from ..models import LichHen
    # SQLite's time() normalizes the fractional seconds on both sides.
    clock = func.time if db.engine.dialect.name == 'sqlite' else lambda value: cast(value, Time)
    return and_(SupportShift.staff_id == staff_id, SupportShift.shift_id.isnot(None),
        SupportShift.branch_id == LichHen.branch_id, SupportShift.work_date == func.date(LichHen.ngaygio),
        clock(SupportShift.start_time) <= clock(LichHen.ngaygio),
        clock(SupportShift.end_time) > clock(LichHen.ngaygio))


def support_appointment(user):
    from ..models import LichHen
    return and_(LichHen.manv == user.manv,
                db.session.query(SupportShift.id).filter(support_match(user.manv)).exists())


def own_appointments(user):
    from ..models import LichHen
    normal = clause(LichHen.branch_id, user=user, manage=False)
    return normal if request.args.get('branch_id') else or_(normal, support_appointment(user))


def customer_clause(column):
    from ..models import LichHen
    user = actor()
    if selected() is None and (user is None or user.role == 'admin' or not Branch.query.filter_by(active=True).first()):
        return true()
    return column.in_(db.session.query(LichHen.makh).filter(clause(LichHen.branch_id)))


def require(branch_id, user=None, manage=None):
    user = user or actor()
    if user is None or user.role == 'admin':
        return
    if branch_id is None and not Branch.query.filter_by(active=True).first():
        return
    if branch_id not in allowed(user, manage):
        raise BranchError('Bạn không có quyền tại cơ sở này.', 403)


def for_new(raw=None, user=None):
    """Choose the sole permitted branch; require an explicit choice otherwise."""
    user = user or actor()
    if raw not in (None, ''):
        branch_id = selected(raw, user)
        if not branch_id:
            raise BranchError('Chọn cơ sở cho dữ liệu mới.')
        return branch_id
    branches = Branch.query.filter_by(active=True)
    ids = allowed(user)
    if ids is not None:
        branches = branches.filter(Branch.id.in_(ids))
    rows = branches.limit(2).all()
    if len(rows) == 1:
        return rows[0].id
    # Installations without branch setup retain their historical single-spa behavior.
    if not rows and not Branch.query.filter_by(active=True).first():
        return None
    raise BranchError('Chọn cơ sở trước khi tiếp tục.')


def info(branch_id):
    branch = db.session.get(Branch, branch_id) if branch_id else None
    return dict(branch_id=branch_id, branch_name=branch.name if branch else 'Chưa gắn cơ sở')


def package_sale_info(purchase):
    if purchase.branch_id is None and (purchase.snapshot_json or {}).get('sale_channel') == 'customer':
        return dict(branch_id=None, branch_name='Trực tuyến toàn hệ thống')
    return info(purchase.branch_id)


def staff_branches(staff_ids):
    from ..models import NhanVien
    result = {staff_id: [] for staff_id in staff_ids}
    query = db.session.query(BranchMembership, Branch).join(Branch).filter(BranchMembership.staff_id.in_(staff_ids), Branch.active.is_(True))
    user = actor()
    if user is not None and user.role != 'admin':
        query = query.filter(Branch.id.in_(allowed(user)))
    for membership, branch in query.order_by(Branch.name, Branch.id):
        person = db.session.get(NhanVien, membership.staff_id)
        result[membership.staff_id].append(dict(id=branch.id, name=branch.name, can_manage=person.role == 'manager'))
    return result


def guard_record_request(values):
    """Authorize record endpoints before their legacy exception handlers."""
    from ..models import LichHen, HoaDon, GoiDichVuPurchase
    endpoint = request.endpoint or ''
    model, record_id = None, None
    if endpoint.startswith('appointment_manage.'):
        model, record_id = LichHen, values.get('malh')
    elif endpoint.startswith('invoice_manage.'):
        if 'appointment_id' in values:
            model, record_id = LichHen, values['appointment_id']
        elif 'invoice_id' in values:
            model, record_id = HoaDon, values['invoice_id']
        elif 'kind' in values:
            model = HoaDon if values['kind'] == 'service' else GoiDichVuPurchase
            record_id = values.get('record_id')
    elif endpoint.startswith('packages.'):
        model, record_id = GoiDichVuPurchase, values.get('purchase_id')
    if model is not None and record_id is not None:
        record = db.session.get(model, record_id)
        if record is not None:
            user = actor()
            if (endpoint.startswith('appointment_manage.') and user and user.role == 'staff'
                    and record.manv == user.manv and LichHen.query.filter(
                        LichHen.malh == record_id, support_appointment(user)).first()):
                return
            require(record.branch_id)
