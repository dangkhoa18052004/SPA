"""Listing appointments/prices must not transfer or materialize service photo blobs."""
import base64
from datetime import datetime
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import event

from app.extensions import db
from app.models import DichVu, LichHen, ChiTietLichHen


@pytest.fixture
def photo_catalog(app):
    image = BytesIO()
    Image.new('RGB', (1000, 800), 'green').save(image, 'PNG')
    photo = image.getvalue()
    with app.app_context():
        services = [DichVu(tendv='Memory active', gia=100000, thoiluong=30, active=True, anhdichvu=photo),
                    DichVu(tendv='Memory inactive', gia=200000, thoiluong=60, active=False, anhdichvu=photo)]
        db.session.add_all(services); db.session.flush()
        appointment = LichHen(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'],
                              ngaygio=datetime(2026, 11, 29, 10), trangthai='completed')
        db.session.add(appointment); db.session.flush()
        db.session.add(ChiTietLichHen(malh=appointment.malh, madv=services[0].madv)); db.session.commit()
        return dict(active=services[0].madv, inactive=services[1].madv, appointment=appointment.malh,
                    customer=app.config['TEST_CUSTOMER_ID'], photo=photo)


def capture_selects(app, request):
    statements = []
    with app.app_context():
        engine = db.engine
    def record(conn, cursor, statement, *args):
        if statement.lstrip().upper().startswith('SELECT'):
            statements.append(statement.lower())
    event.listen(engine, 'before_cursor_execute', record)
    try:
        return request(), statements
    finally:
        event.remove(engine, 'before_cursor_execute', record)


def test_appointment_list_never_selects_photo_bytes(app, client, admin_auth_headers, photo_catalog):
    response, selects = capture_selects(app, lambda: client.get('/api/admin/appointments', headers=admin_auth_headers))
    assert response.status_code == 200
    assert response.json[0]['malh'] == photo_catalog['appointment']
    assert response.json[0]['dichvu_ten'] == 'Memory active'
    assert not any('anhdichvu' in statement or 'anhgoi' in statement for statement in selects)


def test_lightweight_catalog_preserves_inactive_preview_without_publishing_it(app, client, admin_auth_headers, photo_catalog):
    response = client.get('/api/admin/services?images=url', headers=admin_auth_headers)
    assert response.status_code == 200
    active = next(row for row in response.json if row['madv'] == photo_catalog['active'])
    inactive = next(row for row in response.json if row['madv'] == photo_catalog['inactive'])
    assert active['anhdichvu'] is None and active['image_url'].startswith(f"/api/services/{photo_catalog['active']}/image?width=480&v=")
    assert inactive['anhdichvu'] is None and inactive['image_url'].startswith('data:image/webp;base64,')
    with Image.open(BytesIO(base64.b64decode(inactive['image_url'].split(',')[1]))) as image:
        assert max(image.size) <= 480
    assert 'private' in response.headers['Cache-Control'] and 'no-store' in response.headers['Cache-Control']
    assert client.get(f"/api/services/{photo_catalog['inactive']}/image?width=480").status_code == 404
    assert client.get('/api/admin/services?images=url').status_code == 401


def test_active_price_quote_omits_blobs_and_keeps_legacy_contract(app, client, admin_auth_headers, photo_catalog):
    url = f"/api/admin/service-prices?makh={photo_catalog['customer']}"
    response, selects = capture_selects(app, lambda: client.get(url + '&images=url', headers=admin_auth_headers))
    assert response.status_code == 200
    row = next(s for s in response.json['services'] if s['madv'] == photo_catalog['active'])
    assert row['anhdichvu'] is None and 'width=480' in row['image_url']
    # A boolean existence expression is fine; selecting the bytea value is not.
    assert not any('anhdichvu as' in statement for statement in selects)
    legacy = client.get('/api/admin/services', headers=admin_auth_headers).json
    original = next(s for s in legacy if s['madv'] == photo_catalog['active'])
    assert base64.b64decode(original['anhdichvu']) == photo_catalog['photo']


def test_large_skin_photo_is_rejected_before_decoding(monkeypatch):
    from app.services import skin_analysis_service as skin
    image = BytesIO(); Image.new('RGB', (20, 20)).save(image, 'PNG')
    monkeypatch.setattr(skin, 'MAX_PIXELS', 300)
    monkeypatch.setattr(Image, 'MAX_IMAGE_PIXELS', Image.MAX_IMAGE_PIXELS)
    with pytest.raises(skin.SkinAnalysisError, match='Ảnh quá lớn'):
        skin.prepare_image(image.getvalue())
