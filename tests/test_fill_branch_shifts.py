from datetime import date,time
import pytest
from app.extensions import db
from app.models import NhanVien,CaLam
from app.operations_models import AttendancePeriod
from scripts.fill_branch_shifts import fill_branch_shifts
from app.services.attendance_service import OperationsError
from test_business_branches import sites


def test_fill_schedule_is_branch_scoped_and_idempotent(app,sites):
    with app.app_context():
        actor=db.session.get(NhanVien,app.config['TEST_ADMIN_ID'])
        start=date.fromisoformat(sites['day']);end=start.replace(day=start.day+2)
        original=CaLam.query.count()
        plan=fill_branch_shifts(actor,start,end,time(9),time(18))
        assert CaLam.query.count()==original
        assert sum(row['new_shifts'] for row in plan)==4
        fill_branch_shifts(actor,start,end,time(9),time(18),apply=True);db.session.commit()
        for branch in (sites['a'],sites['b']):
            shifts=CaLam.query.filter(CaLam.branch_id==branch,CaLam.ngay.between(start,end)).all()
            assert len(shifts)==3
            for shift in shifts:
                ids={person.manv for person in shift.nhanvien}
                expected=next(set(row['staff_ids']) for row in plan if row['branch_id']==branch)
                assert ids==expected
        again=fill_branch_shifts(actor,start,end,time(9),time(18),apply=True)
        assert sum(r['new_shifts']+r['added_assignments']+r['removed_cross_branch_assignments'] for r in again)==0


def test_locked_period_is_not_modified(app,sites):
    with app.app_context():
        actor=db.session.get(NhanVien,app.config['TEST_ADMIN_ID']);day=date.fromisoformat(sites['day'])
        db.session.add(AttendancePeriod(branch_id=sites['b'],from_date=day,to_date=day,status='LOCKED'));db.session.commit()
        before=CaLam.query.count()
        with pytest.raises(OperationsError):fill_branch_shifts(actor,day,day,time(9),time(18),apply=True)
        assert CaLam.query.count()==before
