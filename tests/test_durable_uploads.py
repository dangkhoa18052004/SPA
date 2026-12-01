import io

from flask_jwt_extended import create_access_token
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import KhachHang, StoredUpload
from app.skin_models import SkinAnalysis
from app.services import upload_storage
from app.services import skin_analysis_service as skin
from test_skin_analysis import enabled, fake_ai, photo, API  # noqa: F401


def test_avatar_survives_an_empty_filesystem(app, client, customer_auth_headers, tmp_path):
    app.config.update(UPLOAD_STORAGE='database', UPLOAD_FOLDER=str(tmp_path / 'first-instance'))
    data = photo().getvalue()
    result = client.post('/api/profile/upload-avatar', headers=customer_auth_headers,
        data={'file': (io.BytesIO(data), 'avatar.jpg')}, content_type='multipart/form-data')
    assert result.status_code == 200
    key = result.json['filename']
    with app.app_context():
        assert StoredUpload.query.count() == 1
        db.session.remove()
    app.config['UPLOAD_FOLDER'] = str(tmp_path / 'replacement-instance')
    response = client.get('/api/profile/avatar/' + key)
    assert response.status_code == 200 and response.data == data
    assert not (tmp_path / 'first-instance').exists()


def test_skin_photo_remains_private_and_is_deleted_with_its_analysis(enabled, client, customer_auth_headers, fake_ai, tmp_path):
    enabled.config.update(UPLOAD_STORAGE='database', UPLOAD_FOLDER=str(tmp_path / 'empty'))
    result = client.post(API, headers=customer_auth_headers,
        data={'image': (photo(), 'skin.jpg'), 'consent': skin.CONSENT_VERSION}, content_type='multipart/form-data')
    assert result.status_code == 200, result.json
    identity = result.json['data']['id']
    with enabled.app_context():
        row = db.session.get(SkinAnalysis, identity)
        key = f'skin/{row.makh}/{row.image_file}'
        assert StoredUpload.query.filter_by(key=key).count() == 1
        other = KhachHang(hoten='Another fixture', taikhoan='other_durable', matkhau='not-used', trangthai='active')
        db.session.add(other); db.session.commit()
        other_headers = {'Authorization': 'Bearer ' + create_access_token(identity=f'customer:{other.makh}')}
    assert client.get(f'{API}/{identity}/image', headers=customer_auth_headers).data == fake_ai.calls[0]
    assert client.get(f'{API}/{identity}/image', headers=other_headers).status_code == 404
    assert client.get('/api/profile/avatar/' + key).status_code == 404
    enabled.config['UPLOAD_FOLDER'] = str(tmp_path / 'next-deploy')
    assert client.get(f'{API}/{identity}/image', headers=customer_auth_headers).status_code == 200
    assert client.delete(f'{API}/{identity}', headers=customer_auth_headers).status_code == 200
    with enabled.app_context():
        assert StoredUpload.query.count() == 0 and db.session.get(SkinAnalysis, identity) is None


def test_skin_upload_rolls_back_when_analysis_commit_fails(enabled, client, customer_auth_headers, fake_ai, monkeypatch):
    enabled.config['UPLOAD_STORAGE'] = 'database'
    def fail():
        raise SQLAlchemyError('Synthetic transaction failure')
    with monkeypatch.context() as scoped:
        scoped.setattr(db.session, 'commit', fail)
        response = client.post(API, headers=customer_auth_headers,
            data={'image': (photo(), 'skin.jpg'), 'consent': skin.CONSENT_VERSION}, content_type='multipart/form-data')
        assert response.status_code == 500 and response.is_json
        assert 'Synthetic transaction failure' not in response.get_data(as_text=True)
    with enabled.app_context():
        assert StoredUpload.query.count() == 0 and SkinAnalysis.query.count() == 0


@pytest.mark.parametrize('key', ['../secret', 'skin/../secret', '/absolute', 'skin\\1\\photo.jpg'])
def test_upload_storage_rejects_path_traversal(key):
    with pytest.raises(ValueError):
        upload_storage.normalized(key)
