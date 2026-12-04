"""Move a customer's future booking without altering services or settled receipts."""
from ..extensions import db
from ..models import HoaDon
from . import appointment_service as appointments, branch_scope, commission_service
from .spa_information import public_locations


def location_data(branch_id, locations=None):
    locations = public_locations() if locations is None else locations
    location = next((item for item in locations if item['id'] == branch_id), None)
    return dict(**branch_scope.info(branch_id),
                branch_address=location['address'] if location else None,
                branch_map_url=location['map_url'] if location else None)


def change_customer_branch(appointment_id, customer_id, branch_id):
    appointment = appointments._lock_appointment(appointment_id)
    if type(customer_id) is not int or appointment.makh != customer_id:
        raise appointments.AppointmentPermissionError('Bạn không có quyền đổi cơ sở của lịch hẹn này.')
    if not appointments.customer_can_modify(appointment):
        raise appointments.AppointmentValidationError('Chỉ đổi cơ sở trước giờ hẹn, khi lịch chưa bắt đầu. Vui lòng liên hệ spa nếu cần hỗ trợ.')
    if branch_id in (None, ''):
        raise appointments.AppointmentValidationError('Vui lòng chọn cơ sở mới.')
    target = branch_scope.selected(branch_id)
    if not target:
        raise appointments.AppointmentValidationError('Vui lòng chọn cơ sở mới.')
    if target == appointment.branch_id:
        return dict(malh=appointment.malh, **location_data(target), manv=appointment.manv)
    if commission_service.settled_for_appointment(appointment.malh):
        raise appointments.AppointmentConflictError('Lịch hẹn đã có hoa hồng được chốt. Vui lòng liên hệ spa để đổi cơ sở.')
    service_ids = [detail.madv for detail in appointment.chitiet if detail.dichvu]
    if not service_ids:
        raise appointments.AppointmentValidationError('Lịch hẹn chưa có dịch vụ để kiểm tra cơ sở mới.')
    staff, _ = appointments.find_available_staff(appointment.ngaygio, service_ids,
        branch_id=target, exclude_malh=appointment.malh)
    if staff is None:
        raise appointments.AppointmentConflictError('Cơ sở mới chưa có nhân viên còn trống vào giờ hẹn này. Vui lòng chọn cơ sở khác hoặc liên hệ spa để đổi giờ.')
    previous = location_data(appointment.branch_id)['branch_name']
    next_location = location_data(target)
    appointments.set_system_note(appointment, 'Đổi cơ sở',
        f"{appointments.vn_now():%H:%M %d/%m/%Y}: {previous} → {next_location['branch_name']} (khách yêu cầu)")
    appointment.branch_id, appointment.manv = target, staff.manv
    # Unpaid invoices follow the booking. Already collected money keeps its original branch.
    for invoice in HoaDon.query.filter_by(malh=appointment.malh).with_for_update():
        if invoice.trangthai == 'Chưa thanh toán':
            invoice.branch_id = target
    from .notification_service import sync_appointment_jobs
    sync_appointment_jobs(appointment)
    db.session.flush()
    return dict(malh=appointment.malh, **next_location, manv=staff.manv,
                nhanvien=staff.hoten, ngaygio=appointment.ngaygio.isoformat())
