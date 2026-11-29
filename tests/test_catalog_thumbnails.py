from io import BytesIO

from PIL import Image

from app.extensions import db
from app.models import DichVu
from app.services.catalog_images import ThumbnailCache


def photo(color='green'):
    output = BytesIO()
    Image.new('RGB', (1400, 1000), color).save(output, 'PNG')
    return output.getvalue()


def test_thumbnail_is_resized_cached_and_revalidated_after_photo_changes(app, client, monkeypatch):
    original = photo()
    with app.app_context():
        service = DichVu(tendv='Thumbnail', gia=100, active=True, anhdichvu=original)
        db.session.add(service); db.session.commit(); identity = service.madv
    url = f'/api/services/{identity}/image?width=480'
    first = client.get(url)
    assert first.status_code == 200 and first.mimetype == 'image/webp'
    with Image.open(BytesIO(first.data)) as thumb:
        assert max(thumb.size) == 480
    assert len(first.data) < len(original)
    with monkeypatch.context() as scoped:
        scoped.setattr(Image, 'open', lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('Decoded cached photo')))
        assert client.get(url, headers={'If-None-Match': first.headers['ETag']}).status_code == 304
    assert client.get(f'/api/services/{identity}/image').data == original
    assert client.get(url.replace('480', '99999')).status_code == 400
    with app.app_context():
        service = db.session.get(DichVu, identity); service.anhdichvu = photo('blue'); db.session.commit()
    updated = client.get(url, headers={'If-None-Match': first.headers['ETag']})
    assert updated.status_code == 200 and updated.headers['ETag'] != first.headers['ETag']
    with app.app_context():
        db.session.get(DichVu, identity).active = False; db.session.commit()
    assert client.get(url).status_code == 404


def test_thumbnail_cache_stays_within_memory_and_entry_limits():
    cache = ThumbnailCache(max_bytes=600, max_items=1)
    cache.render(photo(), 480)
    cache.render(photo('blue'), 480)
    assert cache.size <= 600 and len(cache.items) <= 1


def test_invalid_photo_cannot_break_the_catalog(app, client):
    with app.app_context():
        item = DichVu(tendv='Invalid photo', gia=100, active=True, anhdichvu=b'not an image')
        db.session.add(item); db.session.commit(); identity = item.madv
    assert client.get(f'/api/services/{identity}/image?width=480').status_code == 404
    assert client.get('/api/services?images=url').status_code == 200
