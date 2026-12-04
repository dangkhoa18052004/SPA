"""Disposable two-branch browser fixture; reuses the existing master preview setup."""
from datetime import datetime, time, timedelta
from flask import Flask
from master_ui_preview import main
from app.extensions import db
from app.models import NhanVien, CaLam, LichHen, HoaDon, ThanhToan, ChiTietLichHen, DichVu
from app.operations_models import Branch, BranchMembership, BranchGeoPolicy
from app.services import attendance_service as att
from app.time_utils import vn_now

original_run = Flask.run


def run_two_sites(app, *args, **kwargs):
    with app.app_context():
        a=Branch.query.first();a.name='Bin Spa · Cơ sở A'
        b=Branch(name='Bin Spa · Cơ sở B',address='236 Lê Văn Sỹ')
        db.session.add(b);db.session.flush()
        staff_a=db.session.get(NhanVien,app.config['TEST_STAFF_ID'])
        staff_a.hoten='Nhân viên cơ sở A'
        staff_b=NhanVien(hoten='Nhân viên cơ sở B',taikhoan='branch_browser_b',matkhau='fixture',macv=staff_a.macv,role='staff')
        db.session.add(staff_b);db.session.flush()
        db.session.add(BranchMembership(branch_id=b.id,staff_id=staff_b.manv))
        manager_a=db.session.get(NhanVien,app.config['TEST_MANAGER_ID'])
        manager_a.hoten='Quản lý A'
        manager_b=NhanVien(hoten='Quản lý B',taikhoan='branch_browser_manager_b',matkhau=staff_a.matkhau,macv=staff_a.macv,role='manager')
        db.session.add(manager_b);db.session.flush();app.config['TEST_MANAGER2_ID']=manager_b.manv
        db.session.add_all([BranchMembership(branch_id=a.id,staff_id=manager_a.manv,can_manage=False),
            BranchMembership(branch_id=a.id,staff_id=manager_b.manv,can_manage=False)])
        db.session.add(BranchGeoPolicy(branch_id=b.id,version=1,settings=dict(att.DEFAULT_POLICY,latitude=10.79641817988333,longitude=106.66680719985155),created_by=app.config['TEST_ADMIN_ID']))
        service=DichVu.query.first();day=(vn_now()+timedelta(days=2)).date()
        for branch,staff,amount in [(a,staff_a,100000),(b,staff_b,200000)]:
            shift=CaLam(branch_id=branch.id,ngay=day,giobatdau=time(9),gioketthuc=time(18),sogio=9)
            db.session.add(shift);db.session.flush();staff.calam.append(shift)
            appt=LichHen(branch_id=branch.id,makh=app.config['TEST_CUSTOMER_ID'],manv=staff.manv,ngaygio=datetime.combine(day,time(10)),trangthai='completed')
            db.session.add(appt);db.session.flush();db.session.add(ChiTietLichHen(malh=appt.malh,madv=service.madv))
            invoice=HoaDon(branch_id=branch.id,malh=appt.malh,makh=appt.makh,manv=staff.manv,tongtien=amount,trangthai='Đã thanh toán',ngaylap=datetime.combine(day,time(11)))
            db.session.add(invoice);db.session.flush();db.session.add(ThanhToan(mahd=invoice.mahd,sotien=amount,phuongthuc='Tiền mặt',ngaythanhtoan=datetime.combine(day,time(11))))
        movable=LichHen(branch_id=a.id,makh=app.config['TEST_CUSTOMER_ID'],manv=staff_a.manv,
            ngaygio=datetime.combine(day,time(12)),trangthai='confirmed')
        db.session.add(movable);db.session.flush()
        db.session.add(ChiTietLichHen(malh=movable.malh,madv=service.madv))
        db.session.commit()
        print({'qa_branches': [a.id,b.id], 'qa_day':day.isoformat(), 'qa_movable':movable.malh},flush=True)
    return original_run(app,*args,**kwargs)


if __name__=='__main__':
    Flask.run=run_two_sites
    main()
