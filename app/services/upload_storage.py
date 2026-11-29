"""Preserve existing upload keys while optionally storing bytes in PostgreSQL."""
from pathlib import Path, PurePosixPath
import mimetypes

from flask import current_app

from ..extensions import db
from ..models import StoredUpload


def database_enabled():
    return current_app.config.get('UPLOAD_STORAGE') == 'database'


def normalized(key):
    path = PurePosixPath(key)
    if not key or '\\' in key or path.is_absolute() or '..' in path.parts or str(path) != key or len(key) > 255:
        raise ValueError('Invalid upload key')
    return key


def public_avatar(key):
    try:
        return PurePosixPath(normalized(key)).parts[0].lower() != 'skin'
    except ValueError:
        return False


def write(key, data, content_type):
    key = normalized(key)
    if database_enabled():
        # Flush with the caller's user/analysis transaction, never a separate commit.
        db.session.add(StoredUpload(key=key, content=data, content_type=content_type))
    else:
        path = Path(current_app.config['UPLOAD_FOLDER']) / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def read(key):
    key = normalized(key)
    if database_enabled():
        stored = db.session.query(StoredUpload.content, StoredUpload.content_type).filter_by(key=key).first()
        if stored:
            return bytes(stored[0]), stored[1]
    if not current_app.config.get('UPLOAD_FOLDER'):
        return None
    path = Path(current_app.config['UPLOAD_FOLDER']) / key
    if path.is_file():
        return path.read_bytes(), mimetypes.guess_type(key)[0] or 'application/octet-stream'
    return None


def delete(key):
    key = normalized(key)
    if database_enabled():
        StoredUpload.query.filter_by(key=key).delete(synchronize_session=False)
    path = Path(current_app.config['UPLOAD_FOLDER']) / key
    if path.is_file():
        path.unlink()
