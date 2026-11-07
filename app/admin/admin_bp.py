from flask import Blueprint, render_template, current_app, redirect, request, abort
from ..ui_assets import admin_portal_page, portal_assets

admin_bp = Blueprint('admin_pages', __name__)


@admin_bp.route('/reports')
def reports_page():
    if not current_app.config.get('BI_REPORTS_ENABLED'):
        abort(404)
    assets = portal_assets('src/main.tsx')
    if not assets:
        return 'Vui lòng build giao diện trước khi mở Báo cáo.', 503
    return render_template('operations/portal.html', portal_title='Báo cáo kinh doanh', **assets)


@admin_bp.route('/crm')
def crm_page():
    if not current_app.config.get('CRM_ENABLED'):
        abort(404)
    assets = portal_assets('src/main.tsx')
    if not assets:
        return 'Vui lòng build giao diện trước khi mở Chăm sóc khách hàng.', 503
    return render_template('operations/portal.html', portal_title='Chăm sóc khách hàng', **assets)


@admin_bp.route('/reviews')
def admin_reviews_page():
    return admin_portal_page('Đánh giá khách hàng')



@admin_bp.route('/login')
def admin_login_page():
    """Trang đăng nhập của nhân viên."""
    return admin_portal_page('Đăng nhập nhân viên')

@admin_bp.route('/dashboard')
def admin_dashboard_page():
    """Trang dashboard (yêu cầu JS xác thực)."""
    return admin_portal_page('Tổng quan công việc')

@admin_bp.route('/appointments')
def admin_appointments_page():
    """Trang quản lý lịch hẹn (yêu cầu JS xác thực)."""
    return admin_portal_page('Lịch hẹn')

@admin_bp.route('/staff')
def admin_staff_page():
    """Trang quản lý nhân viên (yêu cầu JS xác thực)."""
    return admin_portal_page('Nhân viên')

@admin_bp.route('/shifts')
def admin_shifts_page():
    """Trang quản lý ca làm (yêu cầu JS xác thực)."""
    return admin_portal_page('Ca làm')

@admin_bp.route('/salary')
def admin_salary_page():
    """Trang quản lý lương (yêu cầu JS xác thực)."""
    if not current_app.config.get('PAYROLL_V2_ENABLED'):
        return render_template('admin/salaries.html')
    return admin_portal_page('Lịch sử lương')

@admin_bp.route('/services')
def admin_services_page():
    """Trang quản lý dịch vụ (yêu cầu JS xác thực)."""
    return admin_portal_page('Dịch vụ')

@admin_bp.route('/chat')
def admin_chat_page():
    """Trang chat (yêu cầu JS xác thực)."""
    return admin_portal_page('Tin nhắn')


@admin_bp.route('/skin-service-map')
def admin_skin_service_map_page():
    """Both shells use the same admin/manager API and explicit approval workflow."""
    return admin_portal_page('Dịch vụ theo loại mụn')

@admin_bp.route('/roles')
def admin_roles_page():
    """Trang quản lý chức vụ (yêu cầu JS xác thực)."""
    return admin_portal_page('Chức vụ')

@admin_bp.route('/customers')
def admin_customers_page():
    """Trang quản lý khách hàng (yêu cầu JS xác thực)."""
    return admin_portal_page('Khách hàng')

@admin_bp.route('/my-schedule')
def staff_schedule_page():
    """Trang lịch làm của tôi (yêu cầu JS xác thực)."""
    return admin_portal_page('Lịch làm của tôi')

@admin_bp.route('/my-salary')
def staff_salary_page():
    """Trang lương của tôi (yêu cầu JS xác thực)."""
    if current_app.config.get('EMPLOYEE_PORTAL_ENABLED') and current_app.config.get('PAYROLL_V2_ENABLED'):
        return redirect('/employee/income')
    return render_template('admin/my_salary.html')

@admin_bp.route('/register-shift')
def staff_register_shift_page():
    """Trang đăng ký ca (yêu cầu JS xác thực)."""
    return admin_portal_page('Đăng ký ca')

@admin_bp.route("/approve-shifts")
def approve_shifts_page():
    """Trang duyệt ca làm (yêu cầu JS xác thực)."""
    return admin_portal_page('Duyệt đăng ký ca')

@admin_bp.route("/invoices")
def admin_invoices_page():
    """Trang quản lý hóa đơn (yêu cầu JS xác thực)."""
    return admin_portal_page('Hóa đơn')

@admin_bp.route("/profile")
def staff_profile_page():
    """Trang xem hồ sơ cá nhân (yêu cầu JS xác thực)."""
    return admin_portal_page('Trang cá nhân')


@admin_bp.route('/<path:unknown_path>')
def unknown_admin_page(unknown_path):
    return admin_portal_page('Không tìm thấy trang', not_found=True), 404

