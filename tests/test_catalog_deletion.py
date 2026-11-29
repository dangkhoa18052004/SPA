import pytest
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import DanhMucDichVu, DichVu, GoiDichVu, GoiDichVuItem, GoiDichVuPurchase, ChiTietHoaDon
from app.services.package_service import save_package


@pytest.fixture
def catalog(app):
    with app.app_context():
        category = DanhMucDichVu(name='Danh mục xóa', slug='danh-muc-xoa', active=True)
        service = DichVu(tendv='Dịch vụ xóa', gia=100000, active=True, category=category)
        db.session.add_all([category, service])
        db.session.flush()
        package = save_package(dict(tengoi='Gói xóa', giagoi=200000,
                                    items=[dict(madv=service.madv, total_sessions=3)]))
        db.session.commit()
        return dict(category=category.id, service=service.madv, package=package.magoi)


def test_delete_category_unassigns_services(app, client, admin_auth_headers, catalog):
    response = client.delete(f"/api/admin/service-categories/{catalog['category']}", headers=admin_auth_headers)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(DanhMucDichVu, catalog['category']) is None
        service = db.session.get(DichVu, catalog['service'])
        assert service.category_id is None and service.active
        assert db.session.get(GoiDichVu, catalog['package']) is not None


def test_delete_package_removes_only_composition_then_service(app, client, admin_auth_headers, catalog):
    # A service belonging to a package cannot be deleted, even before sales.
    url = f"/api/admin/services/{catalog['service']}?permanent=1"
    assert client.delete(url, headers=admin_auth_headers).status_code == 409
    assert client.delete(f"/api/admin/packages/{catalog['package']}", headers=admin_auth_headers).status_code == 200
    with app.app_context():
        assert db.session.get(GoiDichVu, catalog['package']) is None
        assert GoiDichVuItem.query.filter_by(magoi=catalog['package']).count() == 0
        assert db.session.get(DichVu, catalog['service']).active
    assert client.delete(url, headers=admin_auth_headers).status_code == 200
    assert client.delete(url, headers=admin_auth_headers).status_code == 404
    with app.app_context():
        assert db.session.get(DichVu, catalog['service']) is None
        assert db.session.get(DanhMucDichVu, catalog['category']) is not None


@pytest.mark.parametrize('status', ['pending', 'paid', 'cancelled', 'failed'])
def test_cannot_delete_package_with_purchase_history(app, client, admin_auth_headers, catalog, status):
    with app.app_context():
        purchase = GoiDichVuPurchase(makh=app.config['TEST_CUSTOMER_ID'], magoi=catalog['package'],
            amount=200000, payable_amount=200000, status=status, payment_method='cash', snapshot_json={})
        db.session.add(purchase)
        db.session.commit()
        purchase_id = purchase.id
    response = client.delete(f"/api/admin/packages/{catalog['package']}", headers=admin_auth_headers)
    assert response.status_code == 409
    with app.app_context():
        assert db.session.get(GoiDichVu, catalog['package']).active
        assert db.session.get(GoiDichVuPurchase, purchase_id).status == status
        assert GoiDichVuItem.query.filter_by(magoi=catalog['package']).count() == 1


def test_invoice_history_blocks_service_deletion(app, client, admin_auth_headers, create_invoice):
    invoice = create_invoice()
    with app.app_context():
        service = DichVu(tendv='Dịch vụ đã thanh toán', gia=100000, active=True)
        db.session.add(service)
        db.session.flush()
        service_id = service.madv
        row = ChiTietHoaDon(mahd=invoice, madv=service_id, soluong=1, dongia=100000, thanhtien=100000)
        db.session.add(row)
        db.session.commit()
        row_id = row.macthd
    assert client.delete(f'/api/admin/services/{service_id}?permanent=1', headers=admin_auth_headers).status_code == 409
    with app.app_context():
        assert db.session.get(DichVu, service_id).active
        assert db.session.get(ChiTietHoaDon, row_id).madv == service_id


@pytest.mark.parametrize('endpoint', ['service-categories/999999', 'services/999999?permanent=1', 'packages/999999'])
def test_delete_permissions_and_not_found(client, admin_auth_headers, staff_auth_headers, customer_auth_headers, endpoint):
    url = '/api/admin/' + endpoint
    assert client.delete(url).status_code in (401, 403)
    assert client.delete(url, headers=staff_auth_headers).status_code == 403
    assert client.delete(url, headers=customer_auth_headers).status_code == 403
    assert client.delete(url, headers=admin_auth_headers).status_code == 404


def test_concurrent_reference_returns_conflict(app, client, admin_auth_headers, monkeypatch):
    with app.app_context():
        service = DichVu(tendv='Concurrent service', gia=100000, active=True)
        db.session.add(service)
        db.session.commit()
        service_id = service.madv
    def conflict():
        raise IntegrityError('delete', {}, Exception('foreign key'))
    monkeypatch.setattr(db.session, 'commit', conflict)
    assert client.delete(f'/api/admin/services/{service_id}?permanent=1', headers=admin_auth_headers).status_code == 409
    with app.app_context():
        assert db.session.get(DichVu, service_id) is not None
