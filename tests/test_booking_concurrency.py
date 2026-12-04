from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta, time
from test_attendance_concurrency import concurrent_operations
from app.extensions import db
from app.models import KhachHang, NhanVien, ChucVu, DichVu, CaLam, LichHen
from app.services import appointment_service as service
from app.time_utils import vn_now
import pytest
from app.services import payroll_service
from app.operations_models import PayrollPeriod, Branch, BranchMembership


@pytest.mark.parametrize('offset,automatic,second_staff', [(0,False,False),(30,False,False),(60,False,False),(0,True,False),(0,True,True)])
def test_two_independent_transactions_cannot_take_same_technician(concurrent_operations, monkeypatch, offset, automatic, second_staff):
    app = concurrent_operations
    monkeypatch.setattr(service, 'send_appointment_confirmation_email_async', lambda *a: None)
    with app.app_context():
        role = ChucVu.query.first(); role.tencv = 'Kỹ thuật viên'
        staff = NhanVien.query.filter_by(role='staff').first()
        tomorrow = (vn_now() + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
        branch = Branch.query.one()
        shift = CaLam(branch_id=branch.id, ngay=tomorrow.date(), giobatdau=time(8), gioketthuc=time(18), sogio=10, hesoluong=1)
        staff.calam.append(shift)
        if second_staff:
            colleague = NhanVien(hoten='Second technician', taikhoan='second', matkhau='hash', macv=role.macv, role='staff', trangthai=True)
            colleague.calam.append(shift); db.session.add(colleague); db.session.flush()
            db.session.add(BranchMembership(branch_id=branch.id, staff_id=colleague.manv))
        customer = KhachHang(hoten='Race customer', taikhoan='race', matkhau='hash', trangthai='active')
        treatment = DichVu(tendv='Race service', gia=100000, thoiluong=60, active=True)
        db.session.add_all([shift, customer, treatment]); db.session.commit()
        ids = customer.makh, treatment.madv, staff.manv
    barrier = Barrier(2)
    def call(_):
        with app.app_context():
            barrier.wait(timeout=10)
            try:
                result = service.create_appointment(ids[0], [ids[1]], tomorrow + timedelta(minutes=offset * _), manv=None if automatic else ids[2])
                return result['appointment']['trangthai']
            except (service.AppointmentConflictError, service.NoStaffAvailableError):
                db.session.rollback(); return 'conflict'
            finally:
                db.session.remove()
    with ThreadPoolExecutor(max_workers=2) as pool:
        expected = ['confirmed', 'confirmed'] if offset >= 60 or second_staff else ['confirmed', 'conflict']
        assert sorted(pool.map(call, range(2))) == expected
    with app.app_context():
        assert LichHen.query.count() == expected.count('confirmed')


def test_two_tabs_create_one_month_and_finalize_one_version(concurrent_operations):
    app = concurrent_operations
    app.config.update(PAYROLL_V2_ENABLED=True, PAYROLL_V2_CUTOVER_DATE='2026-01-01')
    with app.app_context():
        actor_id = NhanVien.query.filter_by(role='admin').one().manv
        branch_id = Branch.query.first().id
    def race(action):
        barrier = Barrier(2)
        def call(_):
            with app.app_context():
                barrier.wait(timeout=10)
                try:
                    result = action(db.session.get(NhanVien,actor_id))
                    db.session.commit()
                    return result
                except payroll_service.att.OperationsError as error:
                    db.session.rollback(); return error.status
                finally:
                    db.session.remove()
        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(call,range(2)))
    ids = race(lambda actor: payroll_service.monthly_payroll(actor,dict(month='2026-09',branch_id=branch_id)).id)
    assert ids[0] == ids[1]
    with app.app_context():
        period=PayrollPeriod.query.one(); period_id,version=period.id,period.version
    def finalize(actor):
        period=db.session.get(PayrollPeriod,period_id)
        payroll_service.monthly_transition(actor,period,dict(version=version,reason='Chốt đồng thời QA'),'finalize')
        return 200
    assert sorted(race(finalize)) == [200,409]
