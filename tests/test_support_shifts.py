from datetime import datetime, time, timedelta
from decimal import Decimal
import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa

from app.extensions import db
from app.models import CaLam, ChiTietLichHen, DichVu, LichHen
from app.operations_models import BranchGeoPolicy, BranchMembership, SupportShift, PayrollCommissionClaim
from app.services import appointment_service as bookings, attendance_service as att, commission_service
from test_attendance_payroll import operations, punch, approve
from test_business_branches import sites


def endpoint(ops):
    return f"/api/admin/staff/{ops['staff']}/support"


def data(ops, **changes):
    return dict(dict(branch_id=ops['other'], from_date='2026-10-15', to_date='2026-10-15',
        start_time='13:00', end_time='18:00', allowance=50000, reason='Hỗ trợ khách tại BINSPA'), **changes)


def test_support_scope_conflicts_and_cancel(app, client, operations, admin_auth_headers, staff_auth_headers):
    ops, admin = operations, admin_auth_headers
    url = endpoint(ops)
    for headers in (staff_auth_headers, ops['manager_headers']):
        assert client.post(url, headers=headers, json=data(ops)).status_code == 403
        assert client.get(url, headers=headers).status_code == 403
    assert client.post(url, headers=admin, json=data(ops, branch_id=ops['branch'])).status_code == 400
    assert client.post(url, headers=admin, json=data(ops, from_date='2026-10-14')).status_code == 409
    result = client.post(url, headers=admin, json=data(ops, to_date='2026-10-16'))
    assert result.status_code == 201, result.json
    first, second = result.json['ids']
    assert client.post(f"/api/admin/branches/{ops['other']}/members", headers=admin,
        json=dict(staff_ids=[ops['staff']], reason='Chuyển cơ sở')).status_code == 409
    assert client.post(url, headers=admin, json=data(ops)).status_code == 409
    with app.app_context():
        assert BranchMembership.query.filter_by(staff_id=ops['staff']).one().branch_id == ops['branch']
        row = db.session.get(SupportShift, first)
        shift_id = row.shift_id
        for hour, branch, expected in [(12, 'other', False), (13, 'other', True), (17, 'other', True),
                                       (18, 'other', False), (14, 'branch', False)]:
            assert bookings.check_staff_availability(ops['staff'], datetime(2026,10,15,hour), 60,
                branch_id=ops[branch])[0] == expected
        assert bookings.technician_shifts(row.work_date, ops['staff'], ops['other']) == [(time(13), time(18))]
        assert not bookings.check_staff_availability(ops['staff'], datetime(2026,10,15,17,30), 60,
            branch_id=ops['other'])[0]
        normal = CaLam(branch_id=ops['branch'], ngay=row.work_date, giobatdau=time(12), gioketthuc=time(14), sogio=2)
        db.session.add(normal)
        db.session.commit()
        normal_id = normal.maca
    assert client.post('/api/admin/shifts/assign', headers=admin,
        json=dict(maca=normal_id, manv=ops['staff'])).status_code == 409
    assert client.delete(f'/api/admin/shifts/{shift_id}', headers=admin).status_code == 409
    assert client.delete(f'{url}/{first}', headers=admin).status_code == 200
    with app.app_context():
        assert not db.session.get(CaLam, shift_id)
        assert db.session.get(SupportShift, second).shift_id
    assert [r['status'] for r in client.get(url, headers=admin).json['items']] == ['upcoming', 'cancelled']


def test_home_payroll_host_cost_and_gps(app, client, operations, admin_auth_headers, staff_auth_headers, monkeypatch):
    ops, admin = operations, admin_auth_headers
    url = endpoint(ops)
    with app.app_context():
        morning = db.session.get(CaLam, ops['shift'])
        morning.gioketthuc = time(12)
        db.session.add(BranchGeoPolicy(branch_id=ops['other'], version=1,
            settings=dict(att.DEFAULT_POLICY, enabled=True), created_by=app.config['TEST_ADMIN_ID']))
        db.session.commit()
    result = client.post(url, headers=admin, json=data(ops, from_date='2026-10-14', to_date='2026-10-14'))
    assert result.status_code == 201, result.json
    with app.app_context():
        row = SupportShift.query.one()
        shift_id = row.shift_id
        service = DichVu(tendv='Massage', gia=400000, thoiluong=60, commission_percent=10)
        apt = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=ops['staff'], branch_id=ops['other'],
                      ngaygio=datetime(2026,10,14,14), trangthai='confirmed')
        db.session.add_all([service, apt])
        db.session.flush()
        db.session.add(ChiTietLichHen(malh=apt.malh, madv=service.madv))
        db.session.commit()
        malh = apt.malh
    assert client.delete(f"{url}/{result.json['ids'][0]}", headers=admin).status_code == 409
    assert client.get('/api/me/appointments', headers=staff_auth_headers).json['total'] == 1
    assert client.get(f'/api/admin/appointments/{malh}', headers=ops['manager_headers']).status_code == 403
    monkeypatch.setattr(commission_service, 'local_now', lambda: datetime(2026,10,14,15))
    for label, shift, start, minutes in [('home', ops['shift'], 10, 120), ('away', shift_id, 13, 300)]:
        ops['clock']['now'] = datetime(2026,10,14,start - 7, tzinfo=att.UTC)
        r = punch(client, staff_auth_headers, ops, key=label+'-checkin', shift_assignment_id=shift)
        assert r.status_code == 200, r.json
        ops['clock']['now'] += timedelta(minutes=minutes)
        r = punch(client, staff_auth_headers, ops, 'check-out', key=label+'-checkout', shift_assignment_id=shift)
        assert r.status_code == 200, r.json
        session = r.json['session']
        if label == 'away':
            assert session['branch_id'] == ops['other']
            assert approve(client, ops['manager_headers'], session).status_code == 403
        assert approve(client, admin, session, paid_minutes=minutes).status_code == 200
    completed = client.post(f'/api/admin/appointments/{malh}/complete', headers=admin)
    assert completed.status_code == 200, completed.json
    history = client.get(url, headers=admin).json['items'][0]
    assert history['status'] == 'ended' and Decimal(history['commission']) == 40000
    # Even a later permanent transfer cannot redirect the support commission.
    with app.app_context():
        membership = BranchMembership.query.filter_by(staff_id=ops['staff']).one()
        membership.branch_id = ops['other']
        db.session.commit()

    def calculate(branch):
        res = client.post('/api/admin/payroll-month', headers=admin, json=dict(month='2026-10', branch_id=branch))
        assert res.status_code == 200, res.json
        return client.get(f"/api/admin/payroll-periods/{res.json['id']}", headers=admin).json

    host = calculate(ops['other'])
    assert not host['lines'] and Decimal(host['branch_commissions'][0]['amount']) == 40000
    for _ in range(2):
        home = calculate(ops['branch'])
        line, = home['lines']
        assert line['paid_minutes'] == 420
        assert [Decimal(line[k]) for k in ('base','commission','allowance','net')] == [700000,40000,50000,790000]
        assert line['source_snapshot']['commissions'][0]['branch_id'] == ops['other']
        assert line['source_snapshot']['support_allowance'] == 50000
    with app.app_context():
        assert PayrollCommissionClaim.query.one().branch_id == ops['branch']
    adjustment = client.post(f"/api/admin/payroll-lines/{line['id']}/adjust", headers=admin,
        json=dict(version=home['version'], allowance_delta=25000, reason='Phụ cấp đi lại bổ sung'))
    assert adjustment.status_code == 200, adjustment.json
    home = calculate(ops['branch'])
    assert Decimal(home['lines'][0]['allowance']) == 75000
    ops['clock']['now'] += timedelta(days=22)
    for period in (home, host):
        res = client.post(f"/api/admin/payroll-periods/{period['id']}/finalize", headers=admin,
            json=dict(version=period['version'], reason='Chốt công tháng 10'))
        assert res.status_code == 200, res.json
        if period == home:
            # Host must not alter paid time once the home payslip is frozen.
            change = approve(client, admin, session, paid_minutes=240)
            assert change.status_code == 409 and change.json['code'] == 'period_locked'
    assert client.get('/api/me/payslips', headers=staff_auth_headers).json['total'] == 1


def test_host_manager_can_assign_only_inside_support_shift(app, client, admin_auth_headers, staff_auth_headers, sites):
    day = datetime.fromisoformat(sites['day']) + timedelta(days=1)
    staff = sites['staff_a']
    host = sites['b']
    url = f'/api/admin/staff/{staff}/support'
    args = data(dict(other=host), from_date=str(day.date()), to_date=str(day.date()))
    result = client.post(url, headers=admin_auth_headers, json=args)
    assert result.status_code == 201, result.json
    with app.app_context():
        service = DichVu(tendv='Chăm sóc da', gia=300000, thoiluong=60)
        db.session.add(service)
        ids = []
        for hour in (12, 13, 18):
            apt = LichHen(makh=app.config['TEST_CUSTOMER_ID'], branch_id=host,
                ngaygio=day.replace(hour=hour), trangthai='confirmed')
            db.session.add(apt)
            db.session.flush()
            db.session.add(ChiTietLichHen(malh=apt.malh, madv=service.madv))
            ids.append(apt.malh)
        db.session.commit()
        madv = service.madv
    shifts = client.get('/api/admin/shifts', headers=sites['mb'],
        query_string=dict(date_from=str(day.date()), date_to=str(day.date())))
    assert shifts.json[0]['support'] and shifts.json[0]['assigned_staff'][0]['manv'] == staff
    for hour, malh in zip((12, 13, 18), ids):
        params = dict(branch_id=host, ngaygio=day.replace(hour=hour).strftime('%Y-%m-%dT%H:%M'), madv_list=str(madv))
        available = client.get('/api/admin/staff/available', headers=sites['mb'], query_string=params)
        assert (staff in [s['manv'] for s in available.json['available_staff']]) == (hour == 13)
        result = client.post(f'/api/admin/appointments/{malh}/assign', headers=sites['mb'], json=dict(manv=staff))
        assert result.status_code == (200 if hour == 13 else 409), result.json
    assert client.get(f'/api/admin/appointments/{ids[1]}', headers=staff_auth_headers).status_code == 200
    assert client.get(f'/api/admin/appointments/{ids[0]}', headers=staff_auth_headers).status_code == 403
    assert client.get(f'/api/admin/appointments/{ids[1]}', headers=sites['ma']).status_code == 403


def test_support_period_rollback_and_home_lock(app, client, admin_auth_headers, operations):
    ops = operations
    path = endpoint(ops)
    with app.app_context():
        shift = db.session.get(CaLam, ops['shift'])
        shift.ngay = datetime(2026, 10, 16).date()
        db.session.commit()
    result = client.post(path, headers=admin_auth_headers, json=data(ops, to_date='2026-10-16'))
    assert result.status_code == 409
    with app.app_context():
        assert not SupportShift.query.count()
        assert not CaLam.query.filter_by(branch_id=ops['other']).count()
    assert client.post(path, headers=admin_auth_headers, json=data(ops)).status_code == 201
    from app.operations_models import AttendancePeriod
    from app.services import payroll_service
    from app.models import NhanVien
    with app.app_context():
        admin = db.session.get(NhanVien, app.config['TEST_ADMIN_ID'])
        day = datetime(2026, 10, 15).date()
        period = AttendancePeriod(branch_id=ops['branch'], from_date=day, to_date=day)
        assert payroll_service.attendance_readiness(admin, period)['missing'] == 1


def test_support_migration():
    path = Path(__file__).resolve().parents[1] / 'migrations/versions/20261220_0040_support_shift.py'
    spec = importlib.util.spec_from_file_location('support_migration', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with sa.create_engine('sqlite://').begin() as conn, Operations.context(MigrationContext.configure(conn)):
        migration.upgrade()
        assert len(sa.inspect(conn).get_foreign_keys('support_shift')) == 4
        migration.downgrade()
        assert not sa.inspect(conn).has_table('support_shift')
