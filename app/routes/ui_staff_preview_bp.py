"""Staff/admin design previews, with synthetic data and no business API access."""
from datetime import date, timedelta
from flask import Blueprint, abort, make_response, render_template

ui_staff_preview_bp = Blueprint('ui_staff_preview', __name__, url_prefix='/preview/ui')
DEMO_DAY = date(2026, 12, 3)
PEOPLE = (
    dict(id=1, name='Nguyễn Mai Anh', initials='MA', role='Kỹ thuật viên', state='working', shift='09:00–18:00'),
    dict(id=2, name='Trần Minh Thư', initials='MT', role='Kỹ thuật viên', state='working', shift='09:00–18:00'),
    dict(id=3, name='Lê Hoài An', initials='HA', role='Kỹ thuật viên', state='break', shift='09:00–18:00'),
    dict(id=4, name='Phạm Gia Hân', initials='GH', role='Lễ tân', state='working', shift='09:00–18:00'),
    dict(id=5, name='Võ Thanh Hà', initials='TH', role='Kỹ thuật viên', state='off', shift='Nghỉ hôm nay'),
    dict(id=6, name='Đỗ Khánh Linh', initials='KL', role='Quản lý', state='off', shift='Nghỉ hôm nay'),
)
CATALOG = (
    dict(name='Chăm sóc da dịu nhẹ', category='Chăm sóc da', duration=60, price=350000),
    dict(name='Massage thư giãn', category='Chăm sóc cơ thể', duration=75, price=450000),
    dict(name='Gội đầu dưỡng sinh', category='Tóc & da đầu', duration=45, price=250000),
    dict(name='Chăm sóc da cấp ẩm', category='Chăm sóc da', duration=75, price=420000),
)
APPOINTMENT_SPECS = (
    ('09:00', 'Khách mẫu An', 0, 1, 'completed'),
    ('09:15', 'Khách mẫu Bình', 2, 2, 'completed'),
    ('10:00', 'Khách mẫu Châu', 1, 3, 'completed'),
    ('10:30', 'Khách mẫu Dung', 3, 1, 'completed'),
    ('11:00', 'Khách mẫu Giang', 0, 2, 'cancelled'),
    ('13:00', 'Khách mẫu Hà', 1, 1, 'in_progress'),
    ('13:15', 'Khách mẫu Hạnh', 0, 3, 'in_progress'),
    ('14:30', 'Khách mẫu Hương', 2, 2, 'confirmed'),
    ('15:00', 'Khách mẫu Lan', 3, 1, 'confirmed'),
    ('15:30', 'Khách mẫu Linh', 0, 3, 'pending'),
    ('16:00', 'Khách mẫu Mai', 1, 2, 'confirmed'),
    ('17:00', 'Khách mẫu Ngọc', 2, 3, 'pending'),
)


def _appointments():
    return [dict(id=1024 + index, time=time, customer=customer,
                 staff_id=staff_id, staff=PEOPLE[staff_id - 1]['name'],
                 status=status, date=DEMO_DAY.isoformat(), **CATALOG[service])
            for index, (time, customer, service, staff_id, status) in enumerate(APPOINTMENT_SPECS)]


def _attendance():
    rows = []
    for index in range(12):
        person = PEOPLE[index % 4]
        work_day = DEMO_DAY - timedelta(days=index // 4)
        status = 'pending' if index in (0, 1, 3, 4, 5) else 'needs_review' if index in (2, 6) else 'approved'
        rows.append(dict(id=200 + index, staff=person['name'], staff_id=person['id'],
                         date=work_day.isoformat(), planned='09:00–18:00',
                         start='09:12' if index in (2, 6) else '08:57',
                         end='Chưa chấm ra' if index < 4 else '18:02',
                         minutes=0 if index < 4 else 480, status=status,
                         reason='Vào muộn 12 phút, cần đối chiếu' if index in (2, 6) else 'Ca đang diễn ra' if index < 4 else 'Giờ vào/ra đã ghi nhận, chờ đối chiếu' if status == 'pending' else 'Công mẫu đã đối chiếu theo ca, trừ thời gian nghỉ'))
    return rows


def _payroll():
    rows = []
    for index, person in enumerate(PEOPLE):
        base = 5200000 + index * 200000
        commission = 850000 + index * 150000
        allowance = 500000
        deduction = 100000 if index == 2 else 0
        rows.append(dict(id=300 + index, staff=person['name'], staff_id=person['id'],
                         hours=176 - index * 4, base=base, commission=commission,
                         allowance=allowance, deduction=deduction,
                         net=base + commission + allowance - deduction,
                         status='locked' if index > 1 else 'draft', month='11/2026'))
    return rows


ADMIN_PAGES = {
    'dashboard': ('Tổng quan vận hành', 'Theo dõi lịch khách, đội ngũ và kết quả kinh doanh trong một nơi.'),
    'appointments': ('Quản lý lịch hẹn', 'Tra cứu nhanh, xem phân công và theo dõi từng bước phục vụ.'),
    'staff': ('Đội ngũ nhân viên', 'Nhìn rõ ca làm và số lịch khách được phân công hôm nay.'),
    'attendance': ('Đối chiếu chấm công', 'Đặt giờ ca, giờ thực tế và giờ đã duyệt cạnh nhau để dễ kiểm tra.'),
    'payroll': ('Bảng lương tháng', 'Tách rõ lương công, hoa hồng và các khoản điều chỉnh.'),
    'reports': ('Báo cáo kinh doanh', 'Doanh thu, cơ cấu dịch vụ và khối lượng phục vụ theo kỳ.'),
}
EMPLOYEE_PAGES = {
    'today': ('Ngày làm việc của bạn', 'Ca làm và lịch khách được phân công, sắp xếp theo thứ tự cần làm.'),
    'appointments': ('Lịch khách của tôi', 'Theo dõi dịch vụ, giờ hẹn và tình trạng phục vụ của từng khách.'),
    'schedule': ('Lịch làm của tôi', 'Xem ca theo tuần và chủ động sắp xếp thời gian.'),
    'income': ('Công & thu nhập', 'Xem giờ công đã duyệt và từng khoản trong phiếu lương của bạn.'),
}


def _page(role, screen):
    pages = ADMIN_PAGES if role == 'admin' else EMPLOYEE_PAGES
    if screen not in pages:
        abort(404)
    appointments = _appointments()
    attendance = _attendance()
    payroll = _payroll()
    if role == 'employee':
        appointments = [row for row in appointments if row['staff_id'] == 1]
        attendance = [row for row in attendance if row['staff_id'] == 1]
        payroll = [row for row in payroll if row['staff_id'] == 1]
    paid = sum(row['price'] for row in _appointments() if row['status'] == 'completed')
    revenue = [dict(date=(DEMO_DAY - timedelta(days=29-index)).isoformat(),
                    value=paid if index == 29 else 1800000 + ((index * 7) % 13) * 180000)
               for index in range(30)]
    data = dict(role=role, screen=screen, date=DEMO_DAY.isoformat(),
                person=PEOPLE[0], appointments=appointments, attendance=attendance,
                payroll=payroll, people=list(PEOPLE) if role == 'admin' else [PEOPLE[0]],
                revenue=revenue if role == 'admin' else [], catalog=CATALOG,
                shifts=[dict(date=(DEMO_DAY - timedelta(days=10) + timedelta(days=index)).isoformat(),
                             start='09:00', end='18:00', branch='Bin Spa · Ca chính',
                             off=index % 7 == 6) for index in range(21)])
    response = make_response(render_template('preview/portal.html', role=role, screen=screen,
                                            title=pages[screen][0], subtitle=pages[screen][1],
                                            pages=pages, data=data))
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    response.headers['Cache-Control'] = 'no-store'
    return response


@ui_staff_preview_bp.get('/admin', defaults={'screen': 'dashboard'})
@ui_staff_preview_bp.get('/admin/<screen>')
def admin(screen):
    return _page('admin', screen)


@ui_staff_preview_bp.get('/employee', defaults={'screen': 'today'})
@ui_staff_preview_bp.get('/employee/<screen>')
def employee(screen):
    return _page('employee', screen)
