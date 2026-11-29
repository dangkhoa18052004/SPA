from app.extensions import db
from app.models import DichVu


def test_published_category_visible_without_active_services(app, client, admin_auth_headers):
    url = '/api/admin/service-categories'
    created = client.post(url, headers=admin_auth_headers,
                          json={'name': 'Danh mục vừa tạo', 'active': True})
    assert created.status_code == 201
    category = created.json

    def public_row():
        response = client.get('/api/services/categories')
        assert response.status_code == 200
        return next((c for c in response.json['categories'] if c['id'] == category['id']), None)

    assert public_row()['service_count'] == 0
    assert client.get('/api/services', query_string={'category': category['slug'], 'page': 1}).json['services'] == []
    with app.app_context():
        service = DichVu(tendv='Dịch vụ chưa mở', gia=100000, active=False, category_id=category['id'])
        db.session.add(service)
        db.session.commit()
        service_id = service.madv
    assert public_row()['service_count'] == 0
    with app.app_context():
        db.session.get(DichVu, service_id).active = True
        db.session.commit()
    assert public_row()['service_count'] == 1
    assert client.put(f"{url}/{category['id']}", headers=admin_auth_headers,
                      json={'name': category['name'], 'active': False}).status_code == 200
    assert public_row() is None
    assert client.put(f"{url}/{category['id']}", headers=admin_auth_headers,
                      json={'name': 'Danh mục đổi tên', 'active': True}).status_code == 200
    assert public_row()['name'] == 'Danh mục đổi tên'
    assert public_row()['service_count'] == 1


def test_create_rename_hide_category_preserves_service(app, client, admin_auth_headers, staff_auth_headers):
    url = '/api/admin/service-categories'
    assert client.post(url, headers=staff_auth_headers, json={'name':'Chăm sóc'}).status_code == 403
    assert client.post(url, headers=admin_auth_headers, json={'name':'  '}).status_code == 400
    r = client.post(url, headers=admin_auth_headers, json={'name':'Chăm sóc da'})
    assert r.status_code == 201, r.json
    category = r.json
    assert category['slug'] == 'cham-soc-da'
    assert client.post(url, headers=admin_auth_headers, json={'name':'Chăm sóc da'}).status_code == 409
    with app.app_context():
        service = DichVu(tendv='Giữ dịch vụ', gia=100000, thoiluong=60, active=True, category_id=category['id'])
        db.session.add(service); db.session.commit(); service_id=service.madv
    r = client.put(f"{url}/{category['id']}", headers=admin_auth_headers, json={'name':'Danh mục mới','active':False})
    assert r.status_code == 200
    assert category['id'] not in [c['id'] for c in client.get(url,headers=admin_auth_headers).json['categories']]
    assert category['id'] in [c['id'] for c in client.get(url+'?include_hidden=1',headers=admin_auth_headers).json['categories']]
    with app.app_context():
        assert db.session.get(DichVu,service_id).active is True
    public = client.get('/api/services/').json
    # Public payload variants share the same serializer; a hidden category has no metadata.
    from app.services.recommendation_service import serialize_service
    with app.app_context():
        row = serialize_service(db.session.get(DichVu,service_id))
        assert row['category_id'] is None and row['category_name'] is None
