"""README gallery fixture: synthetic data, loopback SQLite, suppressed providers.

python tests/readme_ui_preview.py --port 5098 --all-ui
Then run tests/readme-gallery.playwright.js with Playwright CLI.
"""
from datetime import datetime, time
from pathlib import Path
import branch_ui_preview as fixture
from app.extensions import db
from app.models import NhanVien, KhachHang, DichVu, GoiDichVu, GoiDichVuPurchase, LichHen, CaLam, TinNhan, HoaDon
from app.operations_models import Branch
from app.services import attendance_service as attendance
from app.services.branch_membership_service import assign_staff
from app.time_utils import vn_now

original_run = fixture.original_run


def run_gallery(app, *args, **kwargs):
    # The shared in-memory SQLite connection must also cover auth before-hooks.
    hooks = app.before_request_funcs.get(None, [])
    lock = next(hook for hook in hooks if hook.__name__ == 'lock_request')
    hooks.remove(lock)
    hooks.insert(0, lock)
    with app.app_context():
        assert app.testing and db.engine.dialect.name == 'sqlite'
        app.config.update(VIETQR_BANK_ID='970407', VIETQR_BANK_BIN='970407',
                          VIETQR_ACCOUNT_NO='000000000000', VIETQR_ACCOUNT_NAME='BIN SPA DEMO')
        today = vn_now().date()
        attendance.now_utc = lambda: datetime.combine(today, time(3), attendance.UTC)
        a, b = db.session.get(Branch, 1), db.session.get(Branch, 2)
        a.name, a.address = 'Bin Spa · Cơ sở A', 'Địa chỉ minh họa · TP. Hồ Chí Minh'
        b.name, b.address = 'Bin Spa · Cơ sở B', 'Địa chỉ minh họa · TP. Hồ Chí Minh'
        actor = db.session.get(NhanVien, app.config['TEST_ADMIN_ID'])
        for index, person in enumerate(NhanVien.query.order_by(NhanVien.manv), 1):
            person.hoten = {'admin': 'Quản trị Demo', 'manager': f'Quản lý Demo {index}',
                'letan': 'Lễ tân Demo', 'staff': f'Kỹ thuật viên Demo {index}'}[person.role]
            person.email = f'staff{index}@example.com'
            person.sdt, person.diachi = f'090000{index:04d}', 'Địa chỉ minh họa'
        for index, customer in enumerate(KhachHang.query.order_by(KhachHang.makh), 1):
            customer.hoten = f'Khách hàng Demo {index}'
            customer.email, customer.sdt = f'customer{index}@example.com', f'091000{index:04d}'
            customer.diachi = 'Địa chỉ minh họa'
        assign_staff(actor, a.id, [app.config[k] for k in ('TEST_STAFF_ID', 'TEST_STAFF2_ID', 'TEST_MANAGER_ID', 'TEST_LETAN_ID')], 'README demo')
        # The second-branch technician is created by the shared two-branch fixture.
        technician_b = NhanVien.query.filter_by(taikhoan='branch_browser_b').one()
        assign_staff(actor, b.id, [app.config['TEST_MANAGER2_ID'], technician_b.manv], 'README demo')
        names = ['Chăm sóc da cơ bản', 'Massage đá nóng', 'Gội đầu dưỡng sinh',
                 'Chăm sóc da chuyên sâu', 'Thư giãn toàn thân', 'Chăm sóc tay và móng']
        for index, service in enumerate(DichVu.query.order_by(DichVu.madv)):
            service.tendv = names[index] if index < len(names) else f'Chăm sóc chuyên biệt {index + 1}'
            service.mota = 'Dịch vụ minh họa cho quy trình chăm sóc và đặt lịch tại spa.'
            service.thoiluong = 60 if index < 2 else 30
            service.gia = 350000 if index < 2 else 200000
        cover = (Path(app.static_folder) / 'images/about-bg.jpg').read_bytes()
        for index, package in enumerate(GoiDichVu.query.order_by(GoiDichVu.magoi), 1):
            package.tengoi = 'Gói 10 buổi chăm sóc da' if index == 1 else f'Gói chăm sóc Demo {index}'
            package.mota, package.anhgoi = 'Chủ động theo dõi từng buổi chăm sóc trong tài khoản của bạn.', cover
            package.validity_months = 8
        for purchase in GoiDichVuPurchase.query:
            purchase.snapshot_json = dict(purchase.snapshot_json, tengoi=db.session.get(GoiDichVu, purchase.magoi).tengoi)
        for appointment in LichHen.query:
            if appointment.branch_id is None:
                appointment.branch_id = a.id
        for invoice in HoaDon.query:
            if invoice.branch_id is None:
                appointment = db.session.get(LichHen, invoice.malh) if invoice.malh else None
                invoice.branch_id = appointment.branch_id if appointment else a.id
        TinNhan.query.update({TinNhan.da_doc: True}, synchronize_session=False)
        shift = CaLam(branch_id=a.id, ngay=today, giobatdau=time(9), gioketthuc=time(18), sogio=9, hesoluong=1)
        db.session.add(shift)
        db.session.flush()
        shift.nhanvien.append(db.session.get(NhanVien, app.config['TEST_STAFF_ID']))
        db.session.commit()
    kwargs['threaded'] = True
    return original_run(app, *args, **kwargs)


if __name__ == '__main__':
    fixture.original_run = run_gallery
    fixture.Flask.run = fixture.run_two_sites
    fixture.main()
