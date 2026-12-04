from datetime import datetime,timedelta
from app.extensions import db
from app.models import LichHen
from app.operations_models import Branch
from app.services import appointment_service
from app.services.spa_information import public_locations


def test_appointment_groups_filter_before_paging_and_nearest_first(app,client,customer_auth_headers,monkeypatch):
    now=datetime(2026,12,3,9)
    monkeypatch.setattr(appointment_service,'vn_now',lambda:now)
    with app.app_context():
        customer=app.config['TEST_CUSTOMER_ID']
        rows=[LichHen(makh=customer,ngaygio=now+timedelta(days=n),trangthai=status) for n,status in [(10,'confirmed'),(1,'confirmed'),(-1,'confirmed'),(2,'completed'),(3,'cancelled'),(-2,'in_progress')]]
        db.session.add_all(rows);db.session.commit()
        history={row.malh for row in rows[2:5]}
    result=client.get('/api/appointments/my-appointments?scope=upcoming&page_size=1',headers=customer_auth_headers)
    assert result.status_code==200
    data=result.get_json()
    assert data['total']==3 and data['appointments'][0]['trangthai']=='in_progress' and data['scope']=='upcoming'
    past=client.get('/api/appointments/my-appointments?scope=history',headers=customer_auth_headers).get_json()
    assert {row['malh'] for row in past['appointments']}==history
    assert client.get('/api/appointments/my-appointments?scope=invalid',headers=customer_auth_headers).status_code==400


def test_public_location_uses_only_active_admin_branch(app):
    with app.app_context():
        db.session.add_all([Branch(name='Spa thực tế',address='Địa chỉ thực tế',active=True),Branch(name='Đã đóng',address='Không công bố',active=False)])
        db.session.commit()
        locations=public_locations()
        assert len(locations)==1 and locations[0]['name']=='Spa thực tế'
        assert locations[0]['address']=='Địa chỉ thực tế'
        assert 'maps/search/' in locations[0]['map_url']


def test_empty_admin_branch_does_not_invent_school_addresses(app):
    with app.app_context():
        assert public_locations()==[]


def test_public_map_uses_latest_configured_branch_point(app):
    from urllib.parse import parse_qs,urlsplit
    from app.operations_models import BranchGeoPolicy
    with app.app_context():
        branch=Branch(name='Spa',address='Địa chỉ spa',active=True)
        db.session.add(branch);db.session.flush()
        for version,latitude in [(1,10.5),(2,10.7868622865)]:
            db.session.add(BranchGeoPolicy(branch_id=branch.id,version=version,created_by=app.config['TEST_ADMIN_ID'],settings={'latitude':latitude,'longitude':106.579497929}))
        db.session.commit()
        location=public_locations()[0]
        params=parse_qs(urlsplit(location['map_embed_url']).query)
        assert params['q']==['10.78686229,106.57949793']
        assert params['output']==['embed'] and params['z']==['17']
        assert parse_qs(urlsplit(location['map_url']).query)['query']==params['q']


def test_public_map_falls_back_to_branch_address_without_coordinates(app):
    from urllib.parse import parse_qs,urlsplit
    with app.app_context():
        db.session.add(Branch(name='Spa',address='Địa chỉ spa',active=True));db.session.commit()
        assert parse_qs(urlsplit(public_locations()[0]['map_embed_url']).query)['q']==['Địa chỉ spa']
