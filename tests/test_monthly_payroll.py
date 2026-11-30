from datetime import date, timedelta, datetime
from decimal import Decimal
import pytest
from test_attendance_payroll import operations, finish, approve, close_period
from app.extensions import db
from app.models import NhanVien, DichVu, LichHen, CommissionEntry
from app.operations_models import AttendancePeriod, PayrollPeriod, PayrollCommissionClaim, OperationsAudit, Branch, BranchMembership


def test_monthly_draft_adjust_finalize_reopen(app, client, admin_auth_headers, staff_auth_headers, operations):
    session = finish(client, staff_auth_headers, operations)
    assert approve(client, admin_auth_headers, session).status_code == 200
    data = dict(month='2026-10', branch_id=operations['branch'])
    def calculate():
        r = client.post('/api/admin/payroll-month', headers=admin_auth_headers, json=data)
        assert r.status_code == 200, r.json
        return client.get(f"/api/admin/payroll-periods/{r.json['id']}", headers=admin_auth_headers).json
    draft = calculate()
    assert draft['status'] == 'DRAFT'
    line = draft['lines'][0]
    assert Decimal(line['base']) == 800000
    assert client.post(f"/api/admin/payroll-lines/{line['id']}/adjust", headers=admin_auth_headers,
        json=dict(version=draft['version'], allowance_delta=50000, reason='Thưởng phục vụ tháng')).status_code == 200
    draft = calculate()
    assert draft['lines'][0]['id'] == line['id']
    assert Decimal(draft['lines'][0]['allowance']) == 50000
    path = f"/api/admin/payroll-periods/{draft['id']}"
    body = dict(version=draft['version'], reason='Đã kiểm tra bảng lương')
    assert client.post(path+'/finalize', headers=admin_auth_headers, json=body).status_code == 409
    operations['clock']['now'] += timedelta(days=20)
    result = client.post(path+'/finalize', headers=admin_auth_headers, json=body)
    assert result.status_code == 200, result.json
    assert client.post(path+'/finalize', headers=admin_auth_headers, json=body).status_code == 409
    assert client.get('/api/me/payslips', headers=staff_auth_headers).json['total'] == 1
    final = result.json
    r = client.post(path+'/reopen', headers=admin_auth_headers, json=dict(version=final['version'], reason='Sửa phụ cấp tháng'))
    assert r.status_code == 200, r.json
    published = client.get('/api/me/payslips', headers=staff_auth_headers).json
    assert published['total'] == 1 and published['items'][0]['adjusting'] is True
    assert Decimal(published['items'][0]['net']) == 850000
    draft = calculate()
    r = client.post(path+'/finalize', headers=admin_auth_headers, json=dict(version=draft['version'], reason='Chốt lại sau đối soát'))
    assert r.status_code == 200, r.json
    assert client.get('/api/me/payslips', headers=staff_auth_headers).json['total'] == 1


def test_monthly_permissions_and_invalid_month(client, staff_auth_headers, admin_auth_headers, operations):
    data = dict(month='2026-10', branch_id=operations['branch'])
    assert client.post('/api/admin/payroll-month', headers=staff_auth_headers, json=data).status_code == 403
    data['month'] = '2026-99'
    assert client.post('/api/admin/payroll-month', headers=admin_auth_headers, json=data).status_code == 400


def test_single_admin_can_review_own_attendance_and_payroll(app, client, staff_auth_headers, operations):
    session = finish(client, staff_auth_headers, operations)
    with app.app_context():
        db.session.get(NhanVien, operations['staff']).role = 'admin'
        db.session.commit()
    assert approve(client, staff_auth_headers, session).status_code == 200
    r = client.post('/api/admin/payroll-month', headers=staff_auth_headers,
        json=dict(month='2026-10', branch_id=operations['branch']))
    assert r.status_code == 200, r.json
    period = r.json
    operations['clock']['now'] += timedelta(days=20)
    r = client.post(f"/api/admin/payroll-periods/{period['id']}/finalize", headers=staff_auth_headers,
        json=dict(version=period['version'], reason='Quản trị đối soát tháng'))
    assert r.status_code == 200, r.json


def test_previous_paid_commission_changes_after_next_draft_are_reconciled_once(app, client, admin_auth_headers, operations):
    app.config['PAYROLL_V2_CUTOVER_DATE'] = '2026-09-01'
    with app.app_context():
        service = DichVu(tendv='Hoa hồng nguồn kỳ trước', gia=300000, thoiluong=60)
        apt = LichHen(makh=app.config['TEST_CUSTOMER_ID'],manv=operations['staff'],ngaygio=datetime(2026,9,14,10),trangthai='completed')
        db.session.add_all([service,apt]); db.session.flush()
        entry = CommissionEntry(malh=apt.malh,madv=service.madv,manv=operations['staff'],service_name=service.tendv,
            source_type='regular',base_amount=300000,amount=30000,earned_at=datetime(2026,9,14,17),status='active')
        db.session.add(entry); db.session.commit(); entry_id=entry.id
    def calculate(month):
        r=client.post('/api/admin/payroll-month',headers=admin_auth_headers,json=dict(month=month,branch_id=operations['branch']))
        assert r.status_code==200,r.json
        return client.get(f"/api/admin/payroll-periods/{r.json['id']}",headers=admin_auth_headers).json
    prior=calculate('2026-09')
    r=client.post(f"/api/admin/payroll-periods/{prior['id']}/finalize",headers=admin_auth_headers,
        json=dict(version=prior['version'],reason='Chốt kỳ hoa hồng trước'))
    assert r.status_code==200,r.json
    calculate('2026-10')
    with app.app_context():
        db.session.get(CommissionEntry,entry_id).status='voided'; db.session.commit()
    for _ in range(2):
        current=calculate('2026-10')
        assert Decimal(current['lines'][0]['commission'])==-30000


def test_expand_reopened_partial_payroll_preserves_money_and_published_history(
        app, client, admin_auth_headers, staff_auth_headers, operations):
    session = finish(client, staff_auth_headers, operations)
    with app.app_context():
        service = DichVu(tendv='Commission for partial payroll', gia=300000, thoiluong=60)
        apt = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=operations['staff'],
            ngaygio=datetime(2026, 10, 14, 10), trangthai='completed')
        db.session.add_all([service, apt]); db.session.flush()
        entry = CommissionEntry(malh=apt.malh, madv=service.madv, manv=operations['staff'],
            service_name=service.tendv, source_type='regular', base_amount=300000,
            amount=30000, earned_at=datetime(2026, 10, 14, 17), status='active')
        db.session.add(entry); db.session.commit()
    partial = close_period(app, client, admin_auth_headers, operations, session)
    path = f"/api/admin/payroll-periods/{partial['id']}"
    line_id = partial['lines'][0]['id']
    result = client.post(f'/api/admin/payroll-lines/{line_id}/adjust', headers=admin_auth_headers,
        json=dict(version=partial['version'], allowance_delta=50000, deduction_delta=10000, reason='Keep adjustments'))
    assert result.status_code == 200, result.json
    partial = client.get(path, headers=admin_auth_headers).json
    result = client.post(path + '/finalize', headers=admin_auth_headers,
        json=dict(version=partial['version'], reason='Finalize partial payroll'))
    assert result.status_code == 200, result.json
    locked = result.json
    data = dict(month='2026-10', branch_id=operations['branch'])
    result = client.post('/api/admin/payroll-month', headers=admin_auth_headers, json=data)
    assert result.status_code == 409 and result.json['code'] == 'payroll_overlap_locked'
    assert client.get(path, headers=admin_auth_headers).json['to_date'] == '2026-10-14'
    result = client.post(path + '/reopen', headers=admin_auth_headers,
        json=dict(version=locked['version'], reason='Calculate whole month'))
    assert result.status_code == 200, result.json
    # An empty draft day after the old payroll must not prevent expansion.
    result = client.post('/api/admin/attendance-periods', headers=admin_auth_headers,
        json=dict(branch_id=operations['branch'], from_date='2026-10-15', to_date='2026-10-15'))
    assert result.status_code == 201
    for _ in range(2):
        result = client.post('/api/admin/payroll-month', headers=admin_auth_headers, json=data)
        assert result.status_code == 200, result.json
        assert result.json['id'] == partial['id']
        detail = client.get(path, headers=admin_auth_headers).json
        assert (detail['from_date'], detail['to_date']) == ('2026-10-01', '2026-10-31')
        line = detail['lines'][0]
        assert line['id'] == line_id
        assert [Decimal(line[k]) for k in ('base', 'commission', 'allowance', 'deduction', 'net')] == [800000, 30000, 50000, 10000, 870000]
    published = client.get('/api/me/payslips', headers=staff_auth_headers).json['items'][0]
    assert published['adjusting'] is True and published['to_date'] == '2026-10-14'
    assert Decimal(published['net']) == 870000
    with app.app_context():
        assert AttendancePeriod.query.count() == PayrollPeriod.query.count() == PayrollCommissionClaim.query.count() == 1
        assert OperationsAudit.query.filter_by(action='attendance_period_merged').count() == 1
    operations['clock']['now'] += timedelta(days=20)
    result = client.post(path + '/finalize', headers=admin_auth_headers,
        json=dict(version=detail['version'], reason='Finalize whole month'))
    assert result.status_code == 200, result.json
    published = client.get('/api/me/payslips', headers=staff_auth_headers).json
    assert published['total'] == 1 and published['items'][0]['to_date'] == '2026-10-31'


@pytest.mark.parametrize('ranges,expected_status', [
    ([(date(2026, 10, 1), date(2026, 10, 7)), (date(2026, 10, 8), date(2026, 10, 8))], 200),
    ([(date(2026, 9, 28), date(2026, 10, 7))], 409),
])
def test_monthly_merges_only_contained_empty_drafts(app, client, admin_auth_headers, operations, ranges, expected_status):
    with app.app_context():
        for start, end in ranges:
            db.session.add(AttendancePeriod(branch_id=operations['branch'], from_date=start, to_date=end))
        db.session.commit()
    result = client.post('/api/admin/payroll-month', headers=admin_auth_headers,
        json=dict(month='2026-10', branch_id=operations['branch']))
    assert result.status_code == expected_status, result.json
    with app.app_context():
        assert AttendancePeriod.query.count() == (1 if expected_status == 200 else len(ranges))
        assert PayrollPeriod.query.count() == (1 if expected_status == 200 else 0)


@pytest.mark.parametrize('other_active', [False, True])
@pytest.mark.parametrize('existing_draft', [False, True])
def test_commission_ambiguity_counts_only_active_branches(
        app, client, admin_auth_headers, operations, other_active, existing_draft):
    data = dict(month='2026-10', branch_id=operations['branch'])
    if existing_draft:
        assert client.post('/api/admin/payroll-month', headers=admin_auth_headers, json=data).status_code == 200
    with app.app_context():
        db.session.get(Branch, operations['other']).active = other_active
        db.session.add(BranchMembership(branch_id=operations['other'], staff_id=operations['staff']))
        service = DichVu(tendv='Commission with retired branch', gia=300000, thoiluong=60)
        apt = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=operations['staff'],
            ngaygio=datetime(2026, 10, 14, 10), trangthai='completed')
        db.session.add_all([service, apt]); db.session.flush()
        db.session.add(CommissionEntry(malh=apt.malh, madv=service.madv, manv=operations['staff'],
            service_name=service.tendv, source_type='regular', base_amount=300000,
            amount=30000, earned_at=datetime(2026, 10, 14, 17), status='active'))
        db.session.commit()
    for _ in range(2):
        result = client.post('/api/admin/payroll-month', headers=admin_auth_headers, json=data)
        assert result.status_code == (409 if other_active else 200), result.json
        if not other_active:
            detail = client.get(f"/api/admin/payroll-periods/{result.json['id']}", headers=admin_auth_headers).json
            assert Decimal(detail['lines'][0]['commission']) == 30000
    with app.app_context():
        assert PayrollCommissionClaim.query.count() == (0 if other_active else 1)


def test_new_staff_line_after_reopen_is_hidden_until_published(app, client, admin_auth_headers, staff_auth_headers, operations):
    data = dict(month='2026-10', branch_id=operations['branch'])
    session = finish(client, staff_auth_headers, operations)
    assert approve(client, admin_auth_headers, session).status_code == 200
    operations['clock']['now'] += timedelta(days=20)
    period = client.post('/api/admin/payroll-month', headers=admin_auth_headers, json=data).json
    path = f"/api/admin/payroll-periods/{period['id']}"
    result = client.post(path + '/finalize', headers=admin_auth_headers,
        json=dict(version=period['version'], reason='Publish first payroll'))
    assert result.status_code == 200, result.json
    result = client.post(path + '/reopen', headers=admin_auth_headers,
        json=dict(version=result.json['version'], reason='Add newly reviewed staff'))
    assert result.status_code == 200, result.json
    with app.app_context():
        from app.operations_models import PayrollLine
        line = PayrollLine(period_id=period['id'], staff_id=operations['manager'], paid_minutes=0,
            base=0, overtime=0, commission=0, allowance=50000, deduction=0, net=50000,
            source_snapshot=dict(attendance=[], commissions=[], commission_deltas=[]))
        db.session.add(line); db.session.commit(); line_id = line.id
    headers = operations['manager_headers']
    result = client.get('/api/me/payslips', headers=headers)
    assert result.status_code == 200 and result.json['total'] == 0
    assert client.get(f'/api/me/payslips/{line_id}', headers=headers).status_code == 403
    existing = client.get('/api/me/payslips', headers=staff_auth_headers).json
    assert existing['total'] == 1 and existing['items'][0]['adjusting'] is True
    period = client.get(path, headers=admin_auth_headers).json
    result = client.post(path + '/finalize', headers=admin_auth_headers,
        json=dict(version=period['version'], reason='Publish added staff line'))
    assert result.status_code == 200, result.json
    result = client.get('/api/me/payslips', headers=headers)
    assert result.status_code == 200 and result.json['total'] == 1


@pytest.mark.parametrize('conflict', ['multiple_payrolls', 'later_payroll', 'locked_attendance'])
def test_monthly_expansion_conflicts_leave_periods_unchanged(app, client, admin_auth_headers, operations, conflict):
    with app.app_context():
        first = AttendancePeriod(branch_id=operations['branch'], from_date=date(2026, 10, 1),
            to_date=date(2026, 10, 7), status='LOCKED' if conflict == 'locked_attendance' else 'DRAFT')
        db.session.add(first); db.session.flush()
        if conflict != 'locked_attendance':
            second = AttendancePeriod(branch_id=operations['branch'],
                from_date=date(2026, 10, 8) if conflict == 'multiple_payrolls' else date(2026, 11, 1),
                to_date=date(2026, 10, 14) if conflict == 'multiple_payrolls' else date(2026, 11, 30))
            db.session.add(second); db.session.flush()
            for attendance in (first, second):
                db.session.add(PayrollPeriod(attendance_period_id=attendance.id, branch_id=attendance.branch_id,
                    from_date=attendance.from_date, to_date=attendance.to_date, policy_snapshot={},
                    created_by=app.config['TEST_ADMIN_ID']))
        db.session.commit()
        before = [(p.id, p.from_date, p.to_date, p.status) for p in AttendancePeriod.query.order_by(AttendancePeriod.id)]
    result = client.post('/api/admin/payroll-month', headers=admin_auth_headers,
        json=dict(month='2026-10', branch_id=operations['branch']))
    assert result.status_code == 409, result.json
    with app.app_context():
        assert [(p.id, p.from_date, p.to_date, p.status) for p in AttendancePeriod.query.order_by(AttendancePeriod.id)] == before
        assert OperationsAudit.query.filter(OperationsAudit.action.in_(['attendance_period_merged', 'payroll_expanded'])).count() == 0
