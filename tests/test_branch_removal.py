from app.extensions import db
from app.models import NhanVien
from app.operations_models import Branch, BranchMembership, BranchGeoPolicy, OperationsAudit
from app.services import attendance_service as att
from test_attendance_payroll import operations  # noqa: F401


def test_remove_unused_branch_preserves_audit_but_revokes_access(app, client, admin_auth_headers, operations):
    branch_id=operations['other']
    with app.app_context():
        db.session.add(BranchMembership(branch_id=branch_id,staff_id=operations['staff']))
        db.session.add(BranchGeoPolicy(branch_id=branch_id,version=1,settings=dict(att.DEFAULT_POLICY),created_by=app.config['TEST_ADMIN_ID']))
        db.session.commit()
    url=f'/api/admin/branches/{branch_id}'
    assert client.delete(url,headers=operations['manager_headers']).status_code==403
    assert client.delete(url,headers=admin_auth_headers).status_code==200
    assert client.delete(url,headers=admin_auth_headers).status_code==404
    assert branch_id not in [b['id'] for b in client.get('/api/admin/branches',headers=admin_auth_headers).json['items']]
    with app.app_context():
        assert not db.session.get(Branch,branch_id).active
        assert BranchGeoPolicy.query.filter_by(branch_id=branch_id).count()==1
        assert OperationsAudit.query.filter_by(branch_id=branch_id,action='branch_removed').count()==1
        assert branch_id not in att.allowed_branches(db.session.get(NhanVien,operations['staff']))
    assert client.post(f'{url}/members',headers=admin_auth_headers,json={'all_active':True,'reason':'Cannot restore removed branch'}).status_code==404
    assert client.post(f'{url}/policy',headers=admin_auth_headers,json={'settings':{},'reason':'Cannot update removed branch'}).status_code in (403,404)


def test_removal_blocks_operational_history(app, client, admin_auth_headers, operations):
    url=f"/api/admin/branches/{operations['branch']}"
    assert client.delete(url,headers=admin_auth_headers).status_code==409
    with app.app_context(): assert db.session.get(Branch,operations['branch']).active


def test_cannot_remove_last_or_fixed_branch(app, client, admin_auth_headers, operations):
    with app.app_context():
        Branch.query.filter_by(id=operations['branch']).update({'active':False});db.session.commit()
    url=f"/api/admin/branches/{operations['other']}"
    assert client.delete(url,headers=admin_auth_headers).status_code==409
    app.config.update(ATTENDANCE_SIMPLE_MODE=True,ATTENDANCE_BRANCH_ID=operations['other'])
    assert client.delete(url,headers=admin_auth_headers).status_code==409
