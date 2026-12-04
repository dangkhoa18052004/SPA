"""A staff member has one branch; every assigned manager manages that branch."""
import pytest
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models import NhanVien
from app.operations_models import BranchMembership, OperationsAudit
from app.services import attendance_service as attendance
from test_business_branches import sites
from test_attendance_concurrency import concurrent_operations


def test_assigning_branch_transfers_staff_instead_of_adding_another_membership(app,client,admin_auth_headers,staff_auth_headers,sites):
    response=client.post(f"/api/admin/branches/{sites['b']}/members",headers=admin_auth_headers,
        json={'staff_ids':[sites['staff_a']],'reason':'Chuyển nhân viên sang cơ sở B'})
    assert response.status_code==200,response.json
    assert response.json['assigned']==1 and response.json['moved']==1
    with app.app_context():
        rows=BranchMembership.query.filter_by(staff_id=sites['staff_a']).all()
        assert [row.branch_id for row in rows]==[sites['b']]
        assert attendance.allowed_branches(db.session.get(NhanVien,sites['staff_a']))==[sites['b']]
        assert OperationsAudit.query.filter_by(action='branch_member_set',branch_id=sites['b']).count()==1
    branches=client.get('/api/admin/branches',headers=admin_auth_headers).json['items']
    assert sites['staff_a'] not in [m['staff_id'] for b in branches if b['id']==sites['a'] for m in b['members']]
    assert sites['staff_a'] in [m['staff_id'] for b in branches if b['id']==sites['b'] for m in b['members']]
    me=client.get('/api/me/operations',headers=staff_auth_headers).json
    assert [b['id'] for b in me['branches']]==[sites['b']]


def test_two_managers_in_same_branch_automatically_get_full_branch_management(app,client,admin_auth_headers,sites):
    with app.app_context():
        manager_ids=[m.staff_id for m in BranchMembership.query.join(NhanVien).filter(NhanVien.role=='manager')]
    response=client.post(f"/api/admin/branches/{sites['b']}/members",headers=admin_auth_headers,
        json={'staff_ids':manager_ids,'reason':'Phân hai quản lý vào cơ sở B'})
    assert response.status_code==200,response.json
    with app.app_context():
        for manager_id in manager_ids:
            membership=BranchMembership.query.filter_by(staff_id=manager_id).one()
            assert membership.branch_id==sites['b'] and membership.can_manage
            membership.can_manage=False  # A retired checkbox cannot block the role's branch access.
        db.session.commit()
    for headers in (sites['ma'],sites['mb']):
        me=client.get('/api/me/operations',headers=headers).json
        assert me['managed_branch_ids']==[sites['b']]
        assert client.get('/api/admin/attendance',headers=headers).status_code==200
        assert client.get('/api/admin/payroll-periods',headers=headers).status_code==200
        assert client.post('/api/admin/shifts',headers=headers,json={'ngay':sites['day'],'giobatdau':'15:00','gioketthuc':'16:00','branch_id':sites['b']}).status_code==201
        assert client.post('/api/admin/shifts',headers=headers,json={'ngay':sites['day'],'giobatdau':'15:00','gioketthuc':'16:00','branch_id':sites['a']}).status_code==403
    members=next(b['members'] for b in client.get('/api/admin/branches',headers=admin_auth_headers).json['items'] if b['id']==sites['b'])
    assert all(m['can_manage'] for m in members if m['staff_id'] in manager_ids)


def test_legacy_single_member_endpoint_obeys_one_branch_and_role(app,client,admin_auth_headers,sites):
    with app.app_context():
        manager=NhanVien.query.filter_by(role='manager').order_by(NhanVien.manv).first();manager_id=manager.manv
    response=client.put(f"/api/admin/branches/{sites['b']}/members/{manager_id}",headers=admin_auth_headers,
        json={'can_manage':False,'reason':'Đổi cơ sở qua form cũ'})
    assert response.status_code==200,response.json
    with app.app_context():
        membership=BranchMembership.query.filter_by(staff_id=manager_id).one()
        assert membership.branch_id==sites['b'] and membership.can_manage


def test_role_changes_automatically_update_branch_management(app,client,admin_auth_headers,sites):
    worker=sites['staff_b']
    response=client.put(f'/api/admin/staff/{worker}',headers=admin_auth_headers,data={'role':'manager'})
    assert response.status_code==200,response.json
    with app.app_context():
        assert BranchMembership.query.filter_by(staff_id=worker).one().can_manage
        headers={'Authorization':'Bearer '+create_access_token(identity=f'staff:{worker}')}
    assert client.get('/api/me/operations',headers=headers).json['managed_branch_ids']==[sites['b']]
    assert client.put(f'/api/admin/staff/{worker}',headers=admin_auth_headers,data={'role':'staff'}).status_code==200
    with app.app_context():
        assert not BranchMembership.query.filter_by(staff_id=worker).one().can_manage
        headers={'Authorization':'Bearer '+create_access_token(identity=f'staff:{worker}')}
    assert client.get('/api/me/operations',headers=headers).json['managed_branch_ids']==[]


def test_invalid_bulk_transfer_is_atomic(app,client,admin_auth_headers,sites):
    response=client.post(f"/api/admin/branches/{sites['b']}/members",headers=admin_auth_headers,
        json={'staff_ids':[sites['staff_a'],999999],'reason':'Kiểm tra giao dịch nguyên tử'})
    assert response.status_code==400,response.json
    with app.app_context():
        assert [m.branch_id for m in BranchMembership.query.filter_by(staff_id=sites['staff_a'])]==[sites['a']]


def test_reconciliation_uses_latest_explicit_assignment_instead_of_default_branch(app,sites):
    from app.services.branch_membership_service import reconciliation_plan
    from app.operations_models import Branch
    with app.app_context():
        db.session.add(BranchMembership(branch_id=sites['b'],staff_id=sites['staff_a']))
        admin=NhanVien.query.filter_by(role='admin').first()
        branch=db.session.get(Branch,sites['b'])
        attendance.audit(admin,branch.id,'branch_members_added',branch,None,
            dict(staff_ids=[sites['staff_a']]),'Lần phân vào cơ sở mới')
        attendance.audit(admin,sites['a'],'branch_members_added',db.session.get(Branch,sites['a']),None,
            dict(staff_ids=[]),'Form cũ bấm thêm nhưng không đổi ai')
        db.session.flush()
        result=next(row for row in reconciliation_plan() if row['staff_id']==sites['staff_a'])
        assert result['branch_id']==sites['b']


def test_concurrent_transfers_cannot_leave_staff_in_two_branches(concurrent_operations):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from app.operations_models import Branch
    app=concurrent_operations
    with app.app_context():
        branch_a=Branch.query.one()
        branch_b=Branch(name='Second branch')
        db.session.add(branch_b);db.session.commit()
        staff=NhanVien.query.filter_by(role='staff').first()
        admin=NhanVien.query.filter_by(role='admin').first()
        headers={'Authorization':'Bearer '+create_access_token(identity=f'staff:{admin.manv}')}
        staff_id=staff.manv;branches=[branch_a.id,branch_b.id]
    barrier=Barrier(2)
    def assign(branch_id):
        with app.test_client() as client:
            barrier.wait(timeout=10)
            return client.post(f'/api/admin/branches/{branch_id}/members',headers=headers,
                json={'staff_ids':[staff_id],'reason':'Phân cơ sở đồng thời'}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(assign,branches))==[200,200]
    with app.app_context():
        assert BranchMembership.query.filter_by(staff_id=staff_id).count()==1
