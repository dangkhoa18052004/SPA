from datetime import timedelta, datetime
from decimal import Decimal
from test_attendance_payroll import operations, finish, approve
from app.extensions import db
from app.models import NhanVien, DichVu, LichHen, CommissionEntry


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
