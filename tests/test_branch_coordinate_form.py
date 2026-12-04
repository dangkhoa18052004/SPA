import pytest
from app.services import attendance_service as att
from app.extensions import db
from app.operations_models import Branch, BranchGeoPolicy

LATITUDE = '10.79641817988333'
LONGITUDE = '106.66680719985155'


def test_create_edit_branch_preserves_full_coordinates_and_accepts_legacy_form(app, client, admin_auth_headers):
    app.config['ATTENDANCE_SIMPLE_MODE'] = False
    policy = dict(att.DEFAULT_POLICY, latitude=LATITUDE, longitude=LONGITUDE,
        public_latitude=LATITUDE, public_longitude=LONGITUDE)
    created = client.post('/api/admin/branches', headers=admin_auth_headers,
        json={'name':'Cơ sở tọa độ mới','address':'236 Lê Văn Sỹ','policy':policy})
    assert created.status_code == 201, created.json
    branch_id = created.json['id']
    assert created.json['policy']['latitude'] == float(LATITUDE)
    assert created.json['policy']['longitude'] == float(LONGITUDE)
    assert 'public_latitude' not in created.json['policy']
    saved = client.post(f'/api/admin/branches/{branch_id}/policy', headers=admin_auth_headers,
        json={'settings':policy,'reason':'Lưu đầy đủ tọa độ đã nhập'})
    assert saved.status_code == 201, saved.json
    detail = client.get('/api/admin/branches',headers=admin_auth_headers).json
    branch = next(item for item in detail['items'] if item['id']==branch_id)
    assert branch['policy']['latitude'] == float(LATITUDE)
    assert branch['policy']['longitude'] == float(LONGITUDE)
    with app.app_context():
        assert BranchGeoPolicy.query.filter_by(branch_id=branch_id).count()==2


def test_invalid_coordinates_or_unknown_fields_do_not_create_a_branch(app,client,admin_auth_headers):
    app.config['ATTENDANCE_SIMPLE_MODE'] = False
    for change in ({'latitude':'91'}, {'longitude':'not-a-number'}, {'unexpected_setting':1}):
        response=client.post('/api/admin/branches',headers=admin_auth_headers,
            json={'name':'Không được tạo','policy':dict(att.DEFAULT_POLICY,**change)})
        assert response.status_code==400,response.json
    with app.app_context():
        assert Branch.query.count()==0


def test_simple_site_accepts_numeric_strings_from_coordinate_inputs():
    settings=att.validate_policy(dict(att.DEFAULT_POLICY,
        latitude=str(att.DEFAULT_POLICY['latitude']),longitude=str(att.DEFAULT_POLICY['longitude']),
        public_latitude=None,public_longitude=''))
    assert settings['latitude']==att.DEFAULT_POLICY['latitude']
    assert settings['longitude']==att.DEFAULT_POLICY['longitude']
    with pytest.raises(att.OperationsError):
        att.validate_policy(dict(latitude='NaN'))
