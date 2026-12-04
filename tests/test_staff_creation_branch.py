"""Staff creation and the initial, exclusive branch assignment commit together."""
import pytest
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models import NhanVien
from app.operations_models import Branch, BranchMembership, OperationsAudit
from app.services import branch_membership_service, attendance_service
from test_business_branches import sites


def payload(app, branch_id=None, **changes):
    with app.app_context():
        staff=db.session.get(NhanVien,app.config['TEST_STAFF_ID'])
        values=dict(hoten='Nhân viên chọn cơ sở',taikhoan='staff_choose_branch',matkhau='Qa-staff-create-2026!',
            macv=str(staff.macv),role='staff',trangthai='true')
    if branch_id is not None:values['branch_id']=str(branch_id)
    return dict(values,**changes)


@pytest.mark.parametrize('role,active',[('staff',True),('manager',True),('staff',False)])
def test_create_staff_assigns_selected_branch_and_manager_permissions(app,client,admin_auth_headers,sites,role,active):
    response=client.post('/api/admin/staff/add',headers=admin_auth_headers,
        data=payload(app,sites['b'],role=role,trangthai=str(active).lower()))
    assert response.status_code==201,response.json
    staff_id=response.json['manv']
    assert response.json['branch_id']==sites['b']
    with app.app_context():
        membership=BranchMembership.query.filter_by(staff_id=staff_id).one()
        assert membership.branch_id==sites['b'] and membership.can_manage==(role=='manager')
        assert db.session.get(NhanVien,staff_id).trangthai==active
        assert OperationsAudit.query.filter_by(branch_id=sites['b'],action='branch_member_set').count()==1
        token=create_access_token(identity=f'staff:{staff_id}')
    if role=='manager':
        me=client.get('/api/me/operations',headers={'Authorization':'Bearer '+token}).json
        assert me['managed_branch_ids']==[sites['b']]
    staff=next(s for s in client.get('/api/admin/staff/list-all',headers=admin_auth_headers).json if s['manv']==staff_id)
    assert [b['id'] for b in staff['branches']]==[sites['b']]


@pytest.mark.parametrize('value',[None,'999999','unassigned','-1','1.2'])
def test_invalid_or_missing_branch_does_not_create_staff(app,client,admin_auth_headers,sites,value):
    response=client.post('/api/admin/staff/add',headers=admin_auth_headers,data=payload(app,value))
    assert response.status_code==400,response.json
    with app.app_context():
        assert NhanVien.query.filter_by(taikhoan='staff_choose_branch').count()==0


def test_inactive_branch_cannot_be_selected(app,client,admin_auth_headers,sites):
    with app.app_context():
        db.session.get(Branch,sites['b']).active=False;db.session.commit()
    response=client.post('/api/admin/staff/add',headers=admin_auth_headers,data=payload(app,sites['b']))
    assert response.status_code==400,response.json


def test_only_active_branch_is_selected_for_legacy_callers(app,client,admin_auth_headers,sites):
    with app.app_context():
        db.session.get(Branch,sites['b']).active=False;db.session.commit()
    response=client.post('/api/admin/staff/add',headers=admin_auth_headers,data=payload(app))
    assert response.status_code==201,response.json
    with app.app_context():
        assert BranchMembership.query.filter_by(staff_id=response.json['manv']).one().branch_id==sites['a']


def test_assignment_failure_rolls_back_new_account(app,client,admin_auth_headers,sites,monkeypatch):
    def fail(*args,**kwargs):
        raise attendance_service.OperationsError('Cơ sở đã thay đổi trong lúc lưu',409)
    monkeypatch.setattr(branch_membership_service,'assign_staff',fail)
    response=client.post('/api/admin/staff/add',headers=admin_auth_headers,data=payload(app,sites['b']))
    assert response.status_code==409,response.json
    with app.app_context():
        assert NhanVien.query.filter_by(taikhoan='staff_choose_branch').count()==0
