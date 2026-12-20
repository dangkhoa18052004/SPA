# app/services/appointment_service.py
"""
Appointment Service - Core Business Logic for Spa Appointment Management.
Dùng chung cho Customer Booking, Admin Management, và AI Assistant.
"""
from ..time_utils import vn_iso

import re
from datetime import datetime, date, time, timedelta
from html import escape
from flask import current_app
from sqlalchemy import func, and_, or_, text

from ..extensions import db
from . import branch_scope
from ..operations_models import BranchMembership, SupportShift
from ..time_utils import vn_now, vn_naive
from ..models import (
    LichHen,
    ChiTietLichHen,
    NhanVien,
    ChucVu,
    KhachHang,
    DichVu,
    CaLam,
    nhanvien_calam,
    AppointmentStatus,
)


# ==========================================
# CUSTOM EXCEPTIONS
# ==========================================
class AppointmentServiceError(Exception):
    """Lỗi cơ sở cho các thao tác lịch hẹn."""
    def __init__(self, message, status_code=400, extra=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.extra = extra or {}


class AppointmentNotFoundError(AppointmentServiceError):
    def __init__(self, message="Không tìm thấy lịch hẹn"):
        super().__init__(message, status_code=404)


class AppointmentPermissionError(AppointmentServiceError):
    def __init__(self, message="Bạn không có quyền thực hiện thao tác này"):
        super().__init__(message, status_code=403)


class AppointmentValidationError(AppointmentServiceError):
    def __init__(self, message):
        super().__init__(message, status_code=400)


class AppointmentConflictError(AppointmentServiceError):
    def __init__(self, message="Khung giờ hoặc nhân viên đã bận", conflicts=None):
        super().__init__(message, status_code=409, extra={"conflicts": conflicts or []})
        self.conflicts = conflicts or []


class AppointmentPriceChangedError(AppointmentValidationError):
    def __init__(self):
        super().__init__('Giá dịch vụ vừa thay đổi. Vui lòng tải lại bảng giá rồi đặt lịch.')
        self.status_code = 409
        self.extra = {'code': 'service_price_changed'}


def _confirm_prices(prices, expected):
    if expected is None:
        return
    if not isinstance(expected, dict) or set(expected) != {str(m) for m in prices}:
        raise AppointmentValidationError('Bảng giá xác nhận không hợp lệ')
    from decimal import Decimal, InvalidOperation
    try:
        same = all(Decimal(str(expected[str(m)])) == Decimal(q['unit_price']) for m, q in prices.items())
    except (InvalidOperation, ValueError, TypeError):
        raise AppointmentValidationError('Bảng giá xác nhận không hợp lệ')
    if not same:
        raise AppointmentPriceChangedError()


class NoStaffAvailableError(AppointmentConflictError):
    def __init__(self, message="Không có nhân viên rảnh vào khung giờ này. Vui lòng chọn giờ khác!"):
        super().__init__(message)


# ==========================================
# ASYNC EMAIL HELPERS
# ==========================================
def send_appointment_confirmation_email_async(customer_email, customer_name, appointment_data):
    """Persist confirmation for the worker. The booking caller owns commit/rollback."""
    if not (customer_email or '').strip():
        return
    from .notification_service import enqueue
    appointment = db.session.get(LichHen, appointment_data['malh'])
    if appointment is None:
        raise AppointmentServiceError('Không tìm thấy lịch hẹn để tạo email xác nhận')
    subject_action = 'Xác nhận đặt lịch hẹn'
    subject = f"🌸 Bin Spa - {subject_action} #{appointment_data['malh']}"
    start_dt = appointment_data.get("start_dt")
    end_time_str = appointment_data.get("end_time_str", "")
    services_html = "".join([
        f"<tr><td style='padding: 8px; border-bottom: 1px solid #eee;'>{escape(s['tendv'])}</td>"
        f"<td style='padding: 8px; border-bottom: 1px solid #eee; text-align: right;'>{s['thoiluong']} phút</td></tr>"
        for s in appointment_data.get("services", [])
    ])

    html_content = f"""
    <p>Xin chào <strong>{escape(customer_name or 'Quý khách')}</strong>,</p>
    <p>Cảm ơn bạn đã đặt lịch tại <strong>Bin Spa</strong>. Dưới đây là thông tin lịch hẹn của bạn:</p>
    <div style="background: #faf8f5; padding: 15px; border-radius: 8px; margin: 15px 0;">
        <p><strong>Mã lịch hẹn:</strong> #{appointment_data['malh']}</p>
        <p><strong>Ngày:</strong> {start_dt.strftime('%d/%m/%Y')}</p>
        <p><strong>Giờ:</strong> {start_dt.strftime('%H:%M')} - {end_time_str}</p>
        <p><strong>Kỹ thuật viên:</strong> {escape(appointment_data.get('staff_name') or 'Được chỉ định bởi Spa')}</p>
        <p><strong>Trạng thái:</strong> <span style="color: #28a745; font-weight: bold;">{AppointmentStatus.to_vietnamese(appointment_data.get('trangthai', 'confirmed'))}</span></p>
    </div>
    <table style="width: 100%; border-collapse: collapse; margin-top: 15px;">
        <thead>
            <tr style="background: #f1ebd9;">
                <th style="padding: 8px; text-align: left;">Dịch vụ</th>
                <th style="padding: 8px; text-align: right;">Thời lượng</th>
            </tr>
        </thead>
        <tbody>{services_html}</tbody>
    </table>
    <p style="margin-top: 20px;">Trân trọng,<br><strong>Bin Spa</strong></p>
    """
    return enqueue(appointment, 'booking_confirmation', vn_now(), subject, html_content, 'confirmation')


# ==========================================
# CORE APPOINTMENT LOGIC
# ==========================================

def calculate_total_duration(madv_list):
    """
    Tính tổng thời lượng (phút) của danh sách mã dịch vụ.
    Nếu rỗng hoặc <= 0, mặc định là 60 phút.
    """
    if not madv_list:
        return 60
    
    madv_ids = []
    for item in madv_list:
        try:
            madv_ids.append(int(item))
        except (ValueError, TypeError):
            continue

    if not madv_ids:
        return 60

    services = DichVu.query.filter(DichVu.madv.in_(madv_ids)).all()
    total_minutes = sum(s.thoiluong for s in services if s.thoiluong and s.thoiluong > 0)
    return total_minutes if total_minutes > 0 else 60


TECHNICIAN_POSITION = 'Kỹ thuật viên'


def technician_clause():
    """Ai được nhận khách: vai trò tài khoản 'staff' HOẶC chức vụ "Kỹ thuật viên" (như hiển thị ở ca làm).
    Nhờ vậy quản lý kiêm kỹ thuật viên được xếp ca vẫn nhận lịch; lễ tân/quản lý thuần thì không."""
    position_ids = db.session.query(ChucVu.macv).filter(ChucVu.tencv == TECHNICIAN_POSITION)
    return or_(NhanVien.role == 'staff', NhanVien.macv.in_(position_ids))


def is_technician(staff):
    return bool(staff) and (staff.role == 'staff' or bool(staff.chucvu and staff.chucvu.tencv == TECHNICIAN_POSITION))


def _branch_shifts(query, branch_id):
    from .attendance_service import shifts_in_branches
    member = NhanVien.manv.in_(db.session.query(BranchMembership.staff_id).filter_by(branch_id=branch_id))
    supporting = db.session.query(SupportShift.id).filter(
        SupportShift.shift_id == CaLam.maca, SupportShift.staff_id == NhanVien.manv,
        SupportShift.branch_id == branch_id).exists()
    return shifts_in_branches(query, [branch_id]).filter(or_(member, supporting))


def get_staff_working_at(start_dt, duration_minutes, branch_id=None):
    """
    Lấy danh sách kỹ thuật viên đang hoạt động (role 'staff' hoặc chức vụ Kỹ thuật viên)
    có ca làm việc bao phủ trọn vẹn khung giờ [start_dt, start_dt + duration].
    """
    if isinstance(start_dt, str):
        start_dt = datetime.fromisoformat(start_dt)

    end_dt = start_dt + timedelta(minutes=duration_minutes)
    target_date = start_dt.date()
    if end_dt.date() != target_date:
        return []
    start_time = start_dt.time()
    end_time = end_dt.time()

    branch_id = branch_scope.selected(branch_id)
    staff_query = db.session.query(NhanVien).join(
        nhanvien_calam, NhanVien.manv == nhanvien_calam.c.manv
    ).join(
        CaLam, CaLam.maca == nhanvien_calam.c.maca
    ).filter(
        NhanVien.trangthai == True,
        technician_clause(),
        CaLam.ngay == target_date,
        CaLam.giobatdau <= start_time,
        CaLam.gioketthuc >= end_time
    )
    if branch_id:
        staff_query = _branch_shifts(staff_query, branch_id)
    staff_list = staff_query.distinct().order_by(NhanVien.manv.asc()).all()

    return staff_list


# Standard availability reasons
AVAILABILITY_REASON_AVAILABLE = "available"
AVAILABILITY_REASON_CONFLICT = "appointment_conflict"
AVAILABILITY_REASON_NOT_WORKING = "not_working"
AVAILABILITY_REASON_INACTIVE = "inactive"
AVAILABILITY_REASON_INVALID = "invalid_staff"
AVAILABILITY_REASON_API_ERROR = "api_error"

AVAILABILITY_MESSAGES = {
    AVAILABILITY_REASON_AVAILABLE: "Nhân viên khả dụng",
    AVAILABILITY_REASON_CONFLICT: "Nhân viên đã có lịch hẹn trong khung giờ này",
    AVAILABILITY_REASON_NOT_WORKING: "Nhân viên không có ca làm việc bao phủ khung giờ này",
    AVAILABILITY_REASON_INACTIVE: "Nhân viên không hoạt động hoặc đã nghỉ việc",
    AVAILABILITY_REASON_INVALID: "Nhân viên không tồn tại hoặc không phải kỹ thuật viên",
    AVAILABILITY_REASON_API_ERROR: "Lỗi kiểm tra lịch",
}


def check_staff_availability(manv, start_dt, duration_minutes, exclude_malh=None, branch_id=None):
    """
    Kiểm tra nhân viên `manv` có khả dụng trong khoảng [start_dt, start_dt + duration] hay không.
    Điều kiện:
    1. Nhân viên tồn tại, active (trangthai=True), role='staff'.
    2. Có ca làm việc bao phủ khoảng thời gian này.
    3. Không overlap với bất kỳ lịch hẹn nào đang ở trạng thái pending, confirmed, in_progress.
    
    Returns:
        (is_available: bool, conflicts: list[dict], reason: str)
    """
    branch_id = branch_scope.selected(branch_id)
    if not manv:
        return False, [], AVAILABILITY_REASON_INVALID

    try:
        manv = int(manv)
    except (ValueError, TypeError):
        return False, [], AVAILABILITY_REASON_INVALID

    if isinstance(start_dt, str):
        try:
            start_dt = datetime.fromisoformat(start_dt)
        except ValueError:
            return False, [], AVAILABILITY_REASON_API_ERROR

    staff = db.session.get(NhanVien, manv) if hasattr(db.session, "get") else NhanVien.query.get(manv)
    if not staff:
        return False, [], AVAILABILITY_REASON_INVALID

    if not staff.trangthai:
        return False, [], AVAILABILITY_REASON_INACTIVE

    if not is_technician(staff):
        return False, [], AVAILABILITY_REASON_INVALID
    if branch_id and staff.manv not in {s.manv for s in get_staff_working_at(start_dt, duration_minutes, branch_id)}:
        return False, [], AVAILABILITY_REASON_NOT_WORKING

    end_dt = start_dt + timedelta(minutes=duration_minutes)
    target_date = start_dt.date()
    start_time = start_dt.time()
    end_time = end_dt.time()

    if end_dt.date() != target_date:
        return False, [], AVAILABILITY_REASON_NOT_WORKING

    # 1. Kiểm tra ca làm việc bao phủ
    has_covering_shift = db.session.query(CaLam).join(
        nhanvien_calam, CaLam.maca == nhanvien_calam.c.maca
    ).filter(
        nhanvien_calam.c.manv == manv,
        CaLam.ngay == target_date,
        CaLam.giobatdau <= start_time,
        CaLam.gioketthuc >= end_time
    ).first() is not None

    if not has_covering_shift:
        return False, [], AVAILABILITY_REASON_NOT_WORKING

    return booking_conflicts(manv, start_dt, duration_minutes, exclude_malh)


def booking_conflicts(manv, start_dt, duration_minutes, exclude_malh=None):
    """Check occupied time independently of shifts, including historical corrections."""
    target_date = start_dt.date()
    end_dt = start_dt + timedelta(minutes=duration_minutes)
    # 2. Kiểm tra xung đột lịch hẹn
    start_of_day = datetime.combine(target_date - timedelta(days=1), time.min)
    end_of_day = datetime.combine(target_date + timedelta(days=1), time.max)

    query = LichHen.query.filter(
        LichHen.manv == manv,
        LichHen.ngaygio >= start_of_day,
        LichHen.ngaygio <= end_of_day,
        LichHen.trangthai.in_(AppointmentStatus.ACTIVE_STATUSES)
    )
    if exclude_malh:
        query = query.filter(LichHen.malh != exclude_malh)

    existing_apts = query.all()
    conflicts = []

    for apt in existing_apts:
        apt_duration = 0
        service_names = []
        for detail in apt.chitiet:
            if detail.dichvu:
                service_names.append(detail.dichvu.tendv)
                if detail.dichvu.thoiluong:
                    apt_duration += detail.dichvu.thoiluong
        if apt_duration <= 0:
            apt_duration = 60

        apt_start = apt.ngaygio
        apt_end = apt_start + timedelta(minutes=apt_duration)

        # Xung đột khi khoảng thời gian giao nhau: start_dt < apt_end AND end_dt > apt_start
        if start_dt < apt_end and end_dt > apt_start:
            conflicts.append({
                'malh': apt.malh,
                'ngaygio': apt_start.strftime('%H:%M'),
                'ketthuc': apt_end.strftime('%H:%M'),
                'services': service_names,
                'khachhang': apt.khachhang.hoten if apt.khachhang else "Khách hàng",
            })

    if conflicts:
        return False, conflicts, AVAILABILITY_REASON_CONFLICT

    return True, [], AVAILABILITY_REASON_AVAILABLE


def get_available_staff_for_booking(start_dt, madv_list, branch_id=None):
    """
    Lấy kỹ thuật viên active có ca bao phủ toàn bộ khung giờ và dịch vụ yêu cầu,
    kèm trạng thái rảnh hoặc trùng lịch.
    Dùng cho form booking khách hàng.
    """
    if isinstance(start_dt, str):
        try:
            start_dt = datetime.fromisoformat(start_dt)
        except ValueError:
            raise AppointmentValidationError("Định dạng ngày giờ không hợp lệ (ISO format: YYYY-MM-DDTHH:MM)")

    if not madv_list:
        raise AppointmentValidationError("Vui lòng chọn ít nhất một dịch vụ")

    duration = calculate_total_duration(madv_list)

    technicians = get_staff_working_at(start_dt, duration, branch_id)

    staff_results = []
    for tech in technicians:
        is_avail, conflicts, reason = check_staff_availability(tech.manv, start_dt, duration)
        position = tech.chucvu.tencv if tech.chucvu else "Kỹ thuật viên"
        staff_results.append({
            "manv": tech.manv,
            "hoten": tech.hoten,
            "chucvu": position,
            "chuyenmon": position,
            "anhdaidien": tech.anhnhanvien if hasattr(tech, 'anhnhanvien') else None,
            "available": is_avail,
            "reason": reason,
            "message": AVAILABILITY_MESSAGES.get(reason, reason),
            "conflicts": conflicts,
        })

    return staff_results


def find_available_staff(start_dt, madv_list, branch_id=None, exclude_malh=None):
    """
    Tìm nhân viên khả dụng cho khung giờ và dịch vụ yêu cầu.
    Quy tắc auto-assign:
    - Có ca làm việc bao phủ khung giờ.
    - Không overlap lịch hẹn.
    - Ít lịch hẹn nhất trong ngày (đếm trạng thái active: pending, confirmed, in_progress).
    - Tie-break ổn định: manv ASC.
    
    Returns:
        (best_staff: NhanVien | None, available_candidates: list[dict])
    """
    if isinstance(start_dt, str):
        start_dt = datetime.fromisoformat(start_dt)

    duration = calculate_total_duration(madv_list)
    working_staff_list = get_staff_working_at(start_dt, duration, branch_id)

    if not working_staff_list:
        return None, []

    target_date = start_dt.date()
    start_of_day = datetime.combine(target_date, time.min)
    end_of_day = datetime.combine(target_date + timedelta(days=1), time.min)

    # Đếm số lịch active trong ngày của từng nhân viên
    daily_counts = db.session.query(
        LichHen.manv,
        func.count(LichHen.malh).label('apt_count')
    ).filter(
        LichHen.ngaygio >= start_of_day,
        LichHen.ngaygio < end_of_day,
        LichHen.trangthai.in_(AppointmentStatus.ACTIVE_STATUSES)
    ).group_by(LichHen.manv).all()

    count_map = {row.manv: row.apt_count for row in daily_counts}

    available_candidates = []
    for staff in working_staff_list:
        is_avail, _, _ = check_staff_availability(staff.manv, start_dt, duration, exclude_malh=exclude_malh, branch_id=branch_id)
        if is_avail:
            count = count_map.get(staff.manv, 0)
            available_candidates.append({
                'staff': staff,
                'manv': staff.manv,
                'hoten': staff.hoten,
                'chucvu': staff.chucvu.tencv if staff.chucvu else "Kỹ thuật viên",
                'appointment_count': count
            })

    if not available_candidates:
        return None, []

    # Sort: ít lịch nhất trước, tie-break theo manv nhỏ hơn
    available_candidates.sort(key=lambda x: (x['appointment_count'], x['manv']))
    best_staff = available_candidates[0]['staff']

    return best_staff, available_candidates


def lock_booking_schedule():
    """Serialize schedule mutations until commit, before reading availability.

    One transaction lock is adequate for the single-spa workload and gives create,
    reassignment and duration changes the same lock order (schedule, appointment,
    package). PostgreSQL READ COMMITTED reads fresh rows after the wait.
    """
    if db.engine.dialect.name == 'postgresql':
        db.session.execute(text('SELECT pg_advisory_xact_lock(28112026, 1)'))
    else:
        # A no-op write acquires SQLite's writer lock without a schema change.
        db.session.execute(text('UPDATE nhanvien SET manv = manv WHERE manv = (SELECT MIN(manv) FROM nhanvien)'))


def create_appointment(customer_id, madv_list, start_dt, manv=None, note=None, source='web', package_usages=None,
                       created_by_staff=None, prepay=False, expected_prices=None, branch_id=None):
    """
    Tạo lịch hẹn mới (Atomic transaction).
    Dùng chung cho Customer Booking API, Admin Booking API, và AI Assistant.
    """
    lock_booking_schedule()
    booking_source = 'customer' if source == 'web' else source
    if booking_source not in ('customer', 'admin', 'ai'):
        raise AppointmentValidationError('Nguồn đặt lịch không hợp lệ')
    if booking_source != 'admin':
        created_by_staff = None
    try:
        branch_id = branch_scope.for_new(branch_id)
    except branch_scope.BranchError as error:
        raise AppointmentServiceError(error.description, status_code=error.code) from None

    # 1. Parse & validate start_dt
    if isinstance(start_dt, str):
        try:
            start_dt = datetime.strptime(start_dt, "%Y-%m-%dT%H:%M")
        except ValueError:
            try:
                start_dt = datetime.strptime(start_dt, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                try:
                    start_dt = datetime.fromisoformat(start_dt)
                except ValueError:
                    raise AppointmentValidationError("Định dạng ngày giờ không hợp lệ (cần YYYY-MM-DDTHH:MM)")

    start_dt = vn_naive(start_dt)
    if start_dt < vn_now():
        raise AppointmentValidationError("Không thể đặt lịch trong quá khứ")

    # 2. Validate customer
    if not customer_id:
        raise AppointmentValidationError("Thiếu thông tin khách hàng")
    customer = KhachHang.query.get(customer_id)
    if not customer:
        raise AppointmentValidationError("Không tìm thấy thông tin khách hàng")

    # 3. Validate services
    if not madv_list:
        raise AppointmentValidationError("Vui lòng chọn ít nhất một dịch vụ")

    madv_ids = []
    for m in madv_list:
        try:
            madv_ids.append(int(m))
        except (ValueError, TypeError):
            continue

    if not madv_ids:
        raise AppointmentValidationError("Danh sách dịch vụ không hợp lệ")

    services = DichVu.query.filter(DichVu.madv.in_(madv_ids)).all()
    if len(services) != len(set(madv_ids)):
        raise AppointmentValidationError("Một số dịch vụ không tồn tại trong hệ thống")

    # Kiểm tra dịch vụ có đang active không
    for s in services:
        if hasattr(s, 'active') and s.active is False:
            raise AppointmentValidationError(f"Dịch vụ '{s.tendv}' hiện đang tạm ngừng cung cấp")

    total_duration = sum(s.thoiluong for s in services if s.thoiluong and s.thoiluong > 0)
    if total_duration <= 0:
        total_duration = 60

    # 4. Kiểm tra hoặc tự động gán nhân viên
    assigned_manv = None
    if manv:
        try:
            manv = int(manv)
        except (ValueError, TypeError):
            raise AppointmentValidationError("Mã nhân viên không hợp lệ")

        is_avail, conflicts, reason = check_staff_availability(manv, start_dt, total_duration, branch_id=branch_id)
        if not is_avail:
            staff = db.session.get(NhanVien, manv) if hasattr(db.session, "get") else NhanVien.query.get(manv)
            staff_name = staff.hoten if staff else "Nhân viên"
            reason_msg = AVAILABILITY_MESSAGES.get(reason, reason)
            raise AppointmentConflictError(
                f"{staff_name} không khả dụng trong khung giờ này: {reason_msg}",
                conflicts=conflicts
            )
        assigned_manv = manv
    else:
        best_staff, _ = find_available_staff(start_dt, madv_ids, branch_id)
        if not best_staff:
            raise NoStaffAvailableError("Không có nhân viên rảnh vào khung giờ này. Vui lòng chọn giờ khác!")
        assigned_manv = best_staff.manv

    # 5. Lưu vào database (Atomic Transaction)
    try:
        new_appointment = LichHen(
            branch_id=branch_id,
            makh=customer_id,
            ngaygio=start_dt,
            manv=assigned_manv,
            trangthai=AppointmentStatus.CONFIRMED,
            ghichu=note.strip() if note and isinstance(note, str) else None,
            booking_source=booking_source,
            created_by_staff=created_by_staff,
        )
        db.session.add(new_appointment)
        db.session.flush()

        from . import service_pricing
        pricing_context = service_pricing.context(customer_id, allow_offline=booking_source == 'admin')
        prices = {s.madv: service_pricing.quote(s, pricing_context) for s in services}
        _confirm_prices(prices, expected_prices)
        for madv in madv_ids:
            detail = ChiTietLichHen(
                malh=new_appointment.malh,
                madv=madv,
                price_snapshot=prices[madv]
            )
            db.session.add(detail)

        db.session.flush()
        from .package_service import reserve_usages
        from .notification_service import sync_appointment_jobs
        reserve_usages(new_appointment, [] if package_usages is None else package_usages,
                       require_item_id=booking_source in ('admin', 'ai'))
        sync_appointment_jobs(new_appointment)
        from .recommendation_service import record_business_event
        for madv in madv_ids:
            record_business_event(customer_id, 'book_service', new_appointment.malh, madv=madv)
        prepaid_invoice = None
        if prepay:
            # Khách chọn thanh toán ngay: hóa đơn chờ thanh toán tạo cùng transaction với lịch hẹn.
            from .prepay_service import create_prepaid_invoice
            prepaid_invoice = create_prepaid_invoice(new_appointment)

        # 6. Gửi email xác nhận
        assigned_staff = NhanVien.query.get(assigned_manv) if assigned_manv else None
        end_time_dt = start_dt + timedelta(minutes=total_duration)
        appointment_data = {
            'malh': new_appointment.malh,
            'ngaygio': new_appointment.ngaygio,
            'start_dt': start_dt,
            'end_time_str': end_time_dt.strftime('%H:%M'),
            'trangthai': new_appointment.trangthai,
            'staff_name': assigned_staff.hoten if assigned_staff else "Chưa chỉ định",
            'services': [{
                'madv': s.madv,
                'tendv': s.tendv,
                'thoiluong': s.thoiluong if s.thoiluong else 60,
                'gia': float(s.gia)
            } for s in services]
        }

        if customer.email:
            send_appointment_confirmation_email_async(
                customer.email,
                customer.hoten,
                appointment_data
            )
        db.session.commit()
    except AppointmentValidationError:
        db.session.rollback()
        raise
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi database khi tạo lịch hẹn: {e}", exc_info=True)
        raise AppointmentServiceError("Lỗi hệ thống khi lưu lịch hẹn. Vui lòng thử lại sau!", status_code=500)

    return {
        "success": True,
        "message": "Đặt lịch thành công!",
        "appointment": {
            "malh": new_appointment.malh,
            **branch_scope.info(new_appointment.branch_id),
            "ngaygio": vn_iso(new_appointment.ngaygio),
            "trangthai": new_appointment.trangthai,
            "trangthai_vi": AppointmentStatus.to_vietnamese(new_appointment.trangthai),
            "nhanvien": assigned_staff.hoten if assigned_staff else None,
            "manv": assigned_manv,
            "total_duration": total_duration,
            "end_time": end_time_dt.strftime('%H:%M'),
            "ghichu": new_appointment.ghichu,
            "booking_source": new_appointment.booking_source,
            "created_by_staff": new_appointment.created_by_staff,
            "services": [s['tendv'] for s in appointment_data['services']],
            "payment_option": 'prepay' if prepay else 'at_spa',
            "invoice_id": prepaid_invoice.mahd if prepaid_invoice else None,
        }
    }


CUSTOMER_EDITABLE_STATUSES = (AppointmentStatus.PENDING, AppointmentStatus.CONFIRMED)
NO_SHOW_GRACE_MINUTES = 30
NO_SHOW_EMAIL_MAX_AGE_HOURS = 24


def customer_can_modify(apt, now=None):
    """Khách được hủy/đổi dịch vụ khi lịch chưa bắt đầu và chưa tới giờ hẹn."""
    return apt.trangthai in CUSTOMER_EDITABLE_STATUSES and apt.ngaygio > (now or vn_now())


def _lock_appointment(appointment_id):
    lock_booking_schedule()
    LichHen.query.filter_by(malh=appointment_id).update({LichHen.malh: LichHen.malh}, synchronize_session=False)
    apt = LichHen.query.filter_by(malh=appointment_id).populate_existing().first()
    if not apt:
        raise AppointmentNotFoundError("Không tìm thấy lịch hẹn")
    return apt


SYSTEM_NOTE_KINDS = ('Đổi dịch vụ', 'Check-in', 'Tự động hủy', 'Cần hoàn tiền', 'Đổi nhân viên', 'Đổi cơ sở')
_SYSTEM_NOTE_RE = re.compile(r'\[(Đổi dịch vụ|Check-in|Tự động hủy|Cần hoàn tiền|Đổi nhân viên|Đổi cơ sở)\s+(\d{2}:\d{2} \d{2}/\d{2}/\d{4})([^\]]*)\]')


def set_system_note(apt, kind, text):
    """Ghi chú hệ thống dạng "[kind ...]": mỗi loại chỉ giữ bản mới nhất để ghi chú không dài thêm."""
    pattern = re.compile(r'\s*\[' + re.escape(kind) + r'\s+\d{2}:\d{2} \d{2}/\d{2}/\d{4}[^\]]*\]')
    base = pattern.sub('', apt.ghichu or '').strip()
    note = f'[{kind} {text}]'
    apt.ghichu = f'{base}\n{note}' if base else note


def split_notes(ghichu):
    """Tách ghi chú của khách/nhân viên khỏi ghi chú hệ thống. Lấy bản mới nhất của từng loại."""
    events = {}
    for kind, at, rest in _SYSTEM_NOTE_RE.findall(ghichu or ''):
        events[kind] = dict(at=at, detail=rest.lstrip(':').strip())
    remaining = _SYSTEM_NOTE_RE.sub('', ghichu or '')
    user_note = '\n'.join(line.strip() for line in remaining.splitlines() if line.strip())
    return user_note, events


def change_appointment_services(appointment_id, madv_list, user_id=None, role='customer', package_usages=None,
                                actor_name=None, expected_prices=None):
    """
    Đổi danh sách dịch vụ của một lịch hẹn chưa kết thúc.
    - Khách: chỉ lịch của mình, trạng thái chờ xác nhận/đã xác nhận, trước giờ hẹn.
    - KTV (role staff): chỉ lịch được phân cho mình; lễ tân/quản lý/admin: mọi lịch đang hoạt động
      (kể cả đang thực hiện, khi khách yêu cầu đổi tại quầy).
    - Giữ nguyên giờ hẹn và KTV; kiểm tra lại ca làm/trùng lịch với tổng thời lượng mới.
    - Buổi gói đang giữ cho dịch vụ còn lại được giữ nguyên; dịch vụ bị bỏ thì trả lại buổi.
      package_usages (tùy chọn) chỉ áp cho dịch vụ chưa có buổi gói đang giữ.
    """
    apt = _lock_appointment(appointment_id)
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0 or role not in ('customer', 'staff', 'admin', 'manager', 'letan'):
        raise AppointmentPermissionError("Người thực hiện không hợp lệ")
    if role == 'customer':
        if apt.makh != user_id:
            raise AppointmentPermissionError("Bạn không có quyền sửa lịch hẹn này")
        if not customer_can_modify(apt):
            raise AppointmentValidationError(
                "Chỉ đổi dịch vụ được trước giờ hẹn. Vui lòng liên hệ spa nếu cần hỗ trợ!")
    elif role == 'staff' and apt.manv != user_id:
        raise AppointmentPermissionError("Bạn chỉ đổi dịch vụ cho lịch được phân cho mình")
    if apt.trangthai not in AppointmentStatus.ACTIVE_STATUSES:
        raise AppointmentValidationError(
            f"Không thể đổi dịch vụ của lịch hẹn đã {AppointmentStatus.to_vietnamese(apt.trangthai)}")

    try:
        new_ids = list(dict.fromkeys(int(m) for m in (madv_list or [])))
    except (ValueError, TypeError):
        raise AppointmentValidationError("Danh sách dịch vụ không hợp lệ")
    if not new_ids:
        raise AppointmentValidationError("Vui lòng chọn ít nhất một dịch vụ")
    services = DichVu.query.filter(DichVu.madv.in_(new_ids)).all()
    if len(services) != len(new_ids):
        raise AppointmentValidationError("Một số dịch vụ không tồn tại trong hệ thống")
    old_ids = [d.madv for d in apt.chitiet]
    from . import service_pricing
    pricing_context = service_pricing.context(apt.makh, allow_offline=role != 'customer')
    previous_quotes = {d.madv: service_pricing.booked_quote(d) for d in apt.chitiet}
    quotes = {s.madv: previous_quotes.get(s.madv) or service_pricing.quote(s, pricing_context) for s in services}
    _confirm_prices(quotes, expected_prices)
    for service in services:
        if service.active is False and service.madv not in old_ids:
            raise AppointmentValidationError(f"Dịch vụ '{service.tendv}' hiện đang tạm ngừng cung cấp")
    if set(new_ids) == set(old_ids) and not package_usages:
        raise AppointmentValidationError("Danh sách dịch vụ không thay đổi")

    from . import prepay_service
    prepay_service.ensure_changeable(apt)
    duration = sum(s.thoiluong for s in services if s.thoiluong and s.thoiluong > 0) or 60
    if apt.manv:
        is_avail, conflicts, reason = check_staff_availability(apt.manv, apt.ngaygio, duration, exclude_malh=apt.malh, branch_id=apt.branch_id)
        if not is_avail:
            staff = db.session.get(NhanVien, apt.manv)
            raise AppointmentConflictError(
                f"{staff.hoten if staff else 'Kỹ thuật viên'} không đủ thời gian cho dịch vụ mới "
                f"({duration} phút): {AVAILABILITY_MESSAGES.get(reason, reason)}",
                conflicts=conflicts)

    from ..models import LieuTrinhUsage
    from .package_service import reserve_usages, lock_treatment
    from .notification_service import sync_appointment_jobs
    names = {s.madv: s.tendv for s in services}
    try:
        usages = LieuTrinhUsage.query.filter_by(malh=apt.malh).all()
        for usage in usages:
            if usage.madv not in new_ids:
                if usage.state != 'reserved':
                    raise AppointmentValidationError("Không thể bỏ dịch vụ đã trừ buổi liệu trình")
                lock_treatment(usage.mathe)
                db.session.delete(usage)  # buổi đang giữ quay lại số buổi khả dụng
        covered = {u.madv for u in usages if u.madv in new_ids}
        for detail in list(apt.chitiet):
            if detail.madv not in new_ids:
                db.session.delete(detail)
        for madv in new_ids:
            if madv not in old_ids:
                db.session.add(ChiTietLichHen(malh=apt.malh, madv=madv,
                    price_snapshot=quotes[madv]))
        db.session.flush()
        db.session.expire(apt, ['chitiet'])
        if package_usages:
            if not isinstance(package_usages, list) or any(
                    not isinstance(row, dict) or row.get('madv') in covered for row in package_usages):
                raise AppointmentValidationError("Dịch vụ này đã dùng buổi gói trong lịch hẹn")
            reserve_usages(apt, package_usages, require_item_id=role != 'customer')
        db.session.expire(apt, ['chitiet'])
        prepay_service.sync_after_service_change(apt)
        from .recommendation_service import record_business_event
        for madv in new_ids:
            if madv not in old_ids:
                record_business_event(apt.makh, 'book_service', apt.malh, madv=madv)
        set_system_note(apt, 'Đổi dịch vụ', f"{vn_now():%H:%M %d/%m/%Y}"
                        f"{' bởi ' + actor_name if actor_name else ''}: {', '.join(names[m] for m in new_ids)}")
        sync_appointment_jobs(apt)
        db.session.commit()
    except AppointmentServiceError:
        db.session.rollback()
        raise
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi đổi dịch vụ lịch hẹn {appointment_id}: {e}", exc_info=True)
        raise AppointmentServiceError("Lỗi hệ thống khi đổi dịch vụ", status_code=500)

    return {
        "success": True,
        "message": "Đã cập nhật dịch vụ của lịch hẹn",
        "malh": apt.malh,
        "services": [names[m] for m in new_ids],
        "total_duration": duration,
        "end_time": (apt.ngaygio + timedelta(minutes=duration)).strftime('%H:%M'),
    }


def can_check_in(apt, now=None):
    """Check-in được khi lịch chờ/đã xác nhận và trong ngày hẹn (khách đến sớm hoặc trễ trong ngày)."""
    now = now or vn_now()
    return apt.trangthai in CUSTOMER_EDITABLE_STATUSES and apt.ngaygio.date() == now.date()


def mark_checked_in(apt, now, actor_name=None):
    """Đổi lịch (đã khóa, chờ/đã xác nhận) sang Đang thực hiện + ghi chú Check-in. Người gọi commit."""
    from .notification_service import sync_appointment_jobs
    apt.trangthai = AppointmentStatus.IN_PROGRESS
    set_system_note(apt, 'Check-in', f"{now:%H:%M %d/%m/%Y}{' bởi ' + actor_name if actor_name else ''}")
    sync_appointment_jobs(apt)


def check_in_appointment(appointment_id, user_id=None, role='letan', actor_name=None):
    """
    Ghi nhận khách đã đến: chuyển lịch sang "Đang thực hiện" (in_progress).
    Lịch đã check-in không bị tự hủy vì không đến; nhắc lịch còn chờ được hủy.
    KTV chỉ check-in lịch được phân cho mình; lễ tân/quản lý/admin check-in mọi lịch.
    """
    apt = _lock_appointment(appointment_id)
    if role == 'staff' and apt.manv != user_id:
        raise AppointmentPermissionError("Bạn chỉ check-in lịch được phân cho mình")
    if apt.trangthai not in CUSTOMER_EDITABLE_STATUSES:
        raise AppointmentValidationError(
            f"Không thể check-in lịch hẹn {AppointmentStatus.to_vietnamese(apt.trangthai).lower()}")
    now = vn_now()
    if apt.ngaygio.date() != now.date():
        raise AppointmentValidationError("Chỉ check-in được trong ngày hẹn")
    try:
        mark_checked_in(apt, now, actor_name)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi check-in lịch hẹn {appointment_id}: {e}", exc_info=True)
        raise AppointmentServiceError("Lỗi hệ thống khi check-in", status_code=500)
    late = int((now - apt.ngaygio).total_seconds() // 60)
    return {
        "success": True,
        "message": "Đã check-in, lịch chuyển sang Đang thực hiện"
                   + (f" (trễ {late} phút)" if late > 0 else ""),
        "malh": apt.malh,
        "trangthai": apt.trangthai,
        "trangthai_vi": AppointmentStatus.to_vietnamese(apt.trangthai),
        "checked_in_at": now.isoformat(timespec='minutes'),
    }


def auto_cancel_no_shows(now=None, grace_minutes=None, limit=200):
    """
    Tự hủy lịch chờ xác nhận/đã xác nhận mà khách không đến sau `grace_minutes` (mặc định 30 phút):
    trả lại buổi gói đang giữ, hủy nhắc lịch và xếp email thông báo vào outbox (worker gửi, có retry).
    Mỗi lịch xử lý trong transaction riêng; chạy lặp lại không hủy/gửi trùng.
    """
    from ..models import LieuTrinhUsage
    from .package_service import transition_usages
    from .notification_service import sync_appointment_jobs, enqueue_no_show_cancelled
    now = now or vn_now()
    if grace_minutes is None:
        grace_minutes = current_app.config.get('NO_SHOW_GRACE_MINUTES', NO_SHOW_GRACE_MINUTES)
    cutoff = now - timedelta(minutes=grace_minutes)
    ids = [row[0] for row in db.session.query(LichHen.malh).filter(
        LichHen.trangthai.in_(CUSTOMER_EDITABLE_STATUSES), LichHen.ngaygio <= cutoff,
    ).order_by(LichHen.ngaygio).limit(limit).all()]
    db.session.commit()
    cancelled = []
    for malh in ids:
        try:
            apt = _lock_appointment(malh)
            if apt.trangthai not in CUSTOMER_EDITABLE_STATUSES or apt.ngaygio > cutoff:
                db.session.rollback()
                continue  # đã check-in/hủy ở nơi khác trong lúc chờ khóa
            released = LieuTrinhUsage.query.filter_by(malh=malh, state='reserved').count()
            apt.trangthai = AppointmentStatus.CANCELLED
            transition_usages(apt.malh, 'released')
            sync_appointment_jobs(apt)
            from . import prepay_service
            if prepay_service.on_appointment_cancelled(apt) == 'refund':
                set_system_note(apt, 'Cần hoàn tiền', f"{now:%H:%M %d/%m/%Y}: khách đã thanh toán trước")
            set_system_note(apt, 'Tự động hủy', f"{now:%H:%M %d/%m/%Y}: khách không đến sau {grace_minutes} phút")
            if current_app.config.get('BI_REPORTS_ENABLED'):
                from ..models import AppointmentOutcome
                if not db.session.get(AppointmentOutcome, apt.malh):
                    db.session.add(AppointmentOutcome(malh=apt.malh, outcome='no_show'))
            # Chỉ báo email cho lịch vừa lỡ; lịch tồn đọng lâu ngày chỉ hủy, tránh gửi thư cho lịch đã cũ.
            max_age = current_app.config.get('NO_SHOW_EMAIL_MAX_AGE_HOURS', NO_SHOW_EMAIL_MAX_AGE_HOURS)
            if apt.ngaygio >= now - timedelta(hours=max_age):
                enqueue_no_show_cancelled(apt, released_sessions=released, grace_minutes=grace_minutes)
            db.session.commit()
            cancelled.append(malh)
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Lỗi tự hủy lịch không đến #{malh}: {e}", exc_info=True)
    if cancelled:
        current_app.logger.info(f"[no-show] Tự hủy {len(cancelled)} lịch: {cancelled}")
    return cancelled


def cancel_appointment(appointment_id, user_id=None, role='customer', reason=None):
    """
    Hủy lịch hẹn:
    - Nếu role='customer':
      + Phải là chủ lịch hẹn (apt.makh == user_id).
      + Chỉ hủy lịch chờ xác nhận/đã xác nhận và trước giờ hẹn.
        Quá giờ hẹn mà khách không đến: hệ thống tự hủy sau NO_SHOW_GRACE_MINUTES.
    - Nếu role in ('admin', 'manager', 'letan', 'staff'):
      + Không được hủy nếu đã completed hoặc cancelled.
    """
    apt = _lock_appointment(appointment_id)

    # Kiểm tra quyền
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise AppointmentPermissionError("Thiếu người thực hiện hợp lệ")
    if role == 'customer':
        if apt.makh != user_id:
            raise AppointmentPermissionError("Bạn không có quyền hủy lịch hẹn này")
    elif role not in ('admin', 'manager', 'letan'):
        raise AppointmentPermissionError("Bạn không có quyền hủy lịch hẹn này")
    if reason is not None and (not isinstance(reason, str) or len(reason) > 1000):
        raise AppointmentValidationError("Lý do hủy không hợp lệ")

    # Kiểm tra trạng thái hiện tại
    if apt.trangthai in AppointmentStatus.FINAL_STATUSES:
        raise AppointmentValidationError(
            f"Không thể hủy lịch hẹn đã {AppointmentStatus.to_vietnamese(apt.trangthai)}"
        )

    # Khách chỉ tự hủy trước giờ hẹn; lịch đang thực hiện phải liên hệ spa.
    if role == 'customer':
        if apt.trangthai not in CUSTOMER_EDITABLE_STATUSES:
            raise AppointmentValidationError("Lịch hẹn đang được thực hiện, vui lòng liên hệ spa để được hỗ trợ!")
        if apt.ngaygio <= vn_now():
            raise AppointmentValidationError(
                "Đã đến hoặc quá giờ hẹn nên không thể tự hủy. Vui lòng liên hệ spa để được hỗ trợ!"
            )

    try:
        apt.trangthai = AppointmentStatus.CANCELLED
        from .package_service import transition_usages
        from .notification_service import sync_appointment_jobs
        from . import prepay_service
        transition_usages(apt.malh, 'released')
        sync_appointment_jobs(apt)
        prepaid = prepay_service.on_appointment_cancelled(apt)
        if prepaid == 'refund':
            set_system_note(apt, 'Cần hoàn tiền', f"{vn_now():%H:%M %d/%m/%Y}: khách đã thanh toán trước")
        if reason:
            cancel_str = f"[Lý do hủy: {reason.strip()}]"
            apt.ghichu = f"{apt.ghichu}\n{cancel_str}" if apt.ghichu else cancel_str

        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi khi hủy lịch hẹn {appointment_id}: {e}", exc_info=True)
        raise AppointmentServiceError("Lỗi hệ thống khi hủy lịch hẹn", status_code=500)

    return {
        "success": True,
        "message": "Hủy lịch hẹn thành công" + (
            ". Bạn đã thanh toán trước, Bin Spa sẽ liên hệ để hoàn tiền." if prepaid == 'refund' else ""),
        "refund_required": prepaid == 'refund',
        "malh": apt.malh,
        "trangthai": apt.trangthai,
        "trangthai_vi": AppointmentStatus.to_vietnamese(apt.trangthai)
    }


def update_appointment_status(appointment_id, new_status, user_id=None, role='staff', commit=True):
    """
    Cập nhật trạng thái lịch hẹn:
    - new_status: 'pending', 'confirmed', 'in_progress', 'completed', 'cancelled'
    - Kiểm tra transition hợp lệ.
    - Enqueue post-care cùng transaction nếu hoàn thành; worker gửi sau commit.
    """
    apt = _lock_appointment(appointment_id)

    # Nhân viên role='staff' chỉ được cập nhật lịch của chính mình
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0 or role not in ('staff', 'admin', 'manager', 'letan'):
        raise AppointmentPermissionError("Người thực hiện không hợp lệ")
    if role == 'staff' and apt.manv != user_id:
        raise AppointmentPermissionError("Bạn không có quyền sửa lịch hẹn này")

    norm_status = AppointmentStatus.normalize(new_status)
    if norm_status not in AppointmentStatus.ALL:
        raise AppointmentValidationError(f"Trạng thái '{new_status}' không hợp lệ")

    from ..models import LieuTrinhUsage
    if apt.trangthai in AppointmentStatus.FINAL_STATUSES and norm_status != apt.trangthai:
        if LieuTrinhUsage.query.filter_by(malh=apt.malh).first():
            raise AppointmentValidationError('Không mở lại hoặc đổi trạng thái kết thúc lịch hẹn đã dùng liệu trình')

    # Không thể cập nhật lịch đã ở trạng thái kết thúc (completed/cancelled) trừ khi là admin/manager
    if apt.trangthai in AppointmentStatus.FINAL_STATUSES and norm_status != apt.trangthai and role not in ('admin', 'manager'):
        raise AppointmentValidationError(
            f"Không thể cập nhật lịch hẹn đã {AppointmentStatus.to_vietnamese(apt.trangthai)}"
        )

    try:
        previous_status = apt.trangthai
        if norm_status in AppointmentStatus.ACTIVE_STATUSES and previous_status not in AppointmentStatus.ACTIVE_STATUSES:
            duration = calculate_total_duration([detail.madv for detail in apt.chitiet])
            available, conflicts, reason = booking_conflicts(apt.manv, apt.ngaygio, duration, exclude_malh=apt.malh)
            if not available:
                raise AppointmentConflictError('Khung giờ đã có lịch khác. Vui lòng chọn giờ khác.', conflicts=conflicts)
        apt.trangthai = norm_status
        from .package_service import transition_usages
        from .notification_service import sync_appointment_jobs
        from . import commission_service
        if norm_status == AppointmentStatus.COMPLETED:
            transition_usages(apt.malh, 'consumed')
            commission_service.record_for_appointment(apt)
            from .recommendation_service import record_business_event
            for detail in apt.chitiet:
                record_business_event(apt.makh, 'complete_service', apt.malh, madv=detail.madv)
        elif norm_status == AppointmentStatus.CANCELLED:
            transition_usages(apt.malh, 'released')
            from . import prepay_service
            if prepay_service.on_appointment_cancelled(apt) == 'refund':
                set_system_note(apt, 'Cần hoàn tiền', f"{vn_now():%H:%M %d/%m/%Y}: khách đã thanh toán trước")
        if previous_status == AppointmentStatus.COMPLETED and norm_status != AppointmentStatus.COMPLETED:
            commission_service.void_for_appointment(apt.malh)
        sync_appointment_jobs(apt)
        if commit:
            db.session.commit()
    except AppointmentServiceError:
        db.session.rollback()
        raise
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi cập nhật trạng thái lịch hẹn {appointment_id}: {e}", exc_info=True)
        raise AppointmentServiceError("Lỗi hệ thống khi cập nhật trạng thái", status_code=500)

    return {
        "success": True,
        "message": f"Cập nhật trạng thái thành '{AppointmentStatus.to_vietnamese(norm_status)}' thành công",
        "malh": apt.malh,
        "trangthai": apt.trangthai,
        "trangthai_vi": AppointmentStatus.to_vietnamese(apt.trangthai)
    }


def ensure_staff_reassignable(apt, new_manv):
    """
    Chỉ đổi KTV khi lịch còn hoạt động (chờ xác nhận / đã xác nhận / đang thực hiện).
    Hoa hồng ghi cho người đang gán lúc bấm Hoàn thành, nên lịch đã hoàn thành phải mở lại trước khi đổi;
    nếu hoa hồng cũ đã được trả trong bảng lương thì không đổi được (tránh lệch lương đã chốt).
    """
    if new_manv == apt.manv:
        return
    if apt.trangthai not in AppointmentStatus.ACTIVE_STATUSES:
        raise AppointmentValidationError(
            f"Không thể đổi nhân viên của lịch hẹn {AppointmentStatus.to_vietnamese(apt.trangthai).lower()}. "
            "Mở lại lịch trước khi đổi")
    from . import commission_service
    if commission_service.settled_for_appointment(apt.malh):
        raise AppointmentConflictError(
            "Hoa hồng của lịch này đã được trả trong bảng lương của nhân viên cũ, không thể đổi nhân viên")


def note_staff_change(apt, old_staff, new_staff, actor_name=None):
    old_name = old_staff.hoten if old_staff else 'chưa gán'
    new_name = new_staff.hoten if new_staff else 'chưa gán'
    set_system_note(apt, 'Đổi nhân viên',
                    f"{vn_now():%H:%M %d/%m/%Y}: {old_name} → {new_name}{' bởi ' + actor_name if actor_name else ''}")


def assign_staff_to_appointment(appointment_id, manv, actor_name=None):
    """Gán/đổi nhân viên cho lịch hẹn, kiểm tra trạng thái, hoa hồng đã chốt, ca làm và trùng lịch."""
    apt = _lock_appointment(appointment_id)

    staff = db.session.get(NhanVien, manv)
    if not staff:
        raise AppointmentNotFoundError("Không tìm thấy nhân viên")
    if apt.manv == manv:
        db.session.rollback()
        return {"success": True, "message": f"{staff.hoten} đang phụ trách lịch hẹn #{apt.malh}",
                "malh": apt.malh, "manv": manv, "nhanvien_hoten": staff.hoten}
    try:
        ensure_staff_reassignable(apt, manv)
    except AppointmentServiceError:
        db.session.rollback()
        raise

    # Tính tổng thời lượng của lịch hẹn này
    duration = 0
    for detail in apt.chitiet:
        if detail.dichvu and detail.dichvu.thoiluong:
            duration += detail.dichvu.thoiluong
    if duration <= 0:
        duration = 60

    is_avail, conflicts, reason = check_staff_availability(
        manv, apt.ngaygio, duration, exclude_malh=apt.malh, branch_id=apt.branch_id
    )
    if not is_avail:
        db.session.rollback()
        reason_msg = AVAILABILITY_MESSAGES.get(reason, reason)
        raise AppointmentConflictError(
            f"Nhân viên {staff.hoten} không khả dụng: {reason_msg}",
            conflicts=conflicts
        )

    try:
        from .notification_service import sync_appointment_jobs
        note_staff_change(apt, db.session.get(NhanVien, apt.manv) if apt.manv else None, staff, actor_name)
        apt.manv = manv
        sync_appointment_jobs(apt)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi khi gán nhân viên cho lịch hẹn {appointment_id}: {e}", exc_info=True)
        raise AppointmentServiceError("Lỗi hệ thống khi gán nhân viên", status_code=500)

    return {
        "success": True,
        "message": f"Đã gán nhân viên {staff.hoten} cho lịch hẹn #{apt.malh}",
        "malh": apt.malh,
        "manv": manv,
        "nhanvien_hoten": staff.hoten
    }


SLOT_STEP_MINUTES = 30


def technician_shifts(target_date, manv=None, branch_id=None):
    """Ca làm trong ngày của kỹ thuật viên đang hoạt động – chỉ họ nhận khách (xem technician_clause)."""
    query = db.session.query(CaLam.giobatdau, CaLam.gioketthuc).join(
        nhanvien_calam, CaLam.maca == nhanvien_calam.c.maca
    ).join(NhanVien, NhanVien.manv == nhanvien_calam.c.manv).filter(
        CaLam.ngay == target_date, technician_clause(), NhanVien.trangthai.is_(True))
    if manv:
        query = query.filter(NhanVien.manv == manv)
    branch_id = branch_scope.selected(branch_id)
    if branch_id:
        query = _branch_shifts(query, branch_id)
    return query.all()


def slot_times(target_date=None, duration=60, manv=None, branch_id=None):
    """Giờ bắt đầu hợp lệ trong ngày, bước 30 phút, nằm trọn trong ca làm của kỹ thuật viên.
    Không có ca nào → danh sách rỗng (spa chưa mở lịch ngày đó)."""
    times = set()
    for start, end in technician_shifts(target_date, manv, branch_id) if target_date else []:
        current = datetime.combine(target_date, start)
        if current.minute % SLOT_STEP_MINUTES:  # làm tròn lên mốc :00/:30
            current += timedelta(minutes=SLOT_STEP_MINUTES - current.minute % SLOT_STEP_MINUTES)
        current = current.replace(second=0, microsecond=0)
        last_start = datetime.combine(target_date, end) - timedelta(minutes=duration)
        while current <= last_start:
            times.add(current.time())
            current += timedelta(minutes=SLOT_STEP_MINUTES)
    return sorted(times)


def _slot_available(slot_dt, duration, manv=None, branch_id=None):
    if manv:
        return check_staff_availability(manv, slot_dt, duration, branch_id=branch_id)[0]
    return any(check_staff_availability(staff.manv, slot_dt, duration)[0]
               for staff in get_staff_working_at(slot_dt, duration, branch_id))


def day_availability(target_date, madv=None, manv=None, madv_list=None, branch_id=None):
    """
    Khung giờ trong ngày cho tổng thời lượng các dịch vụ đã chọn, theo ca làm thật của kỹ thuật viên.
    - slot.reason: 'past' | 'full' (KTV có ca nhưng kín lịch) | 'available'.
    - status ngày: 'ok' | 'no_technician' (chưa có KTV nào có ca) | 'too_long' (ca ngắn hơn dịch vụ) | 'full' | 'past'.
    Server vẫn kiểm tra lại khi tạo lịch; đây chỉ là gợi ý cho giao diện.
    """
    if isinstance(target_date, str):
        target_date = datetime.strptime(target_date, "%Y-%m-%d").date()
    ids = madv_list if madv_list else ([madv] if madv else [])
    duration = calculate_total_duration(ids)
    try:
        manv_int = int(manv) if manv else None
    except (ValueError, TypeError):
        manv_int = None

    now = vn_now()
    slots = []
    for slot_time in slot_times(target_date, duration, manv_int, branch_id):
        slot_dt = datetime.combine(target_date, slot_time)
        if slot_dt < now:
            available, reason = False, "past"
        else:
            available = _slot_available(slot_dt, duration, manv_int, branch_id)
            reason = "available" if available else "full"
        slots.append({"time": slot_time.strftime("%H:%M"), "available": available, "reason": reason})

    if not slots:
        # Có ca nhưng không ca nào đủ dài cho tổng thời lượng → 'too_long'; không có ca → 'no_technician'.
        status = "too_long" if technician_shifts(target_date, manv_int, branch_id) else "no_technician"
    elif any(s["available"] for s in slots):
        status = "ok"
    elif all(s["reason"] == "past" for s in slots):
        status = "past"
    else:
        status = "full"
    return {"slots": slots, "status": status, "duration": duration}


def get_available_slots(target_date, madv=None, manv=None, madv_list=None, branch_id=None):
    """Danh sách khung giờ (giữ tương thích): xem day_availability để biết lý do theo ngày."""
    return day_availability(target_date, madv=madv, manv=manv, madv_list=madv_list, branch_id=branch_id)["slots"]


def suggest_next_slots(after_date, madv_list=None, manv=None, days=14, limit=3):
    """Gợi ý tối đa `limit` ngày tiếp theo còn chỗ, mỗi ngày lấy giờ sớm nhất."""
    if isinstance(after_date, str):
        after_date = datetime.strptime(after_date, "%Y-%m-%d").date()
    suggestions = []
    for offset in range(1, days + 1):
        day = after_date + timedelta(days=offset)
        first = next((s for s in get_available_slots(day, manv=manv, madv_list=madv_list) if s["available"]), None)
        if first:
            suggestions.append({"date": day.isoformat(), "time": first["time"]})
            if len(suggestions) >= limit:
                break
    return suggestions
