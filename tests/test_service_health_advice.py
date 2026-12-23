"""Spa-written health advice per service: admin edits it, customers see it, the migration fills it."""
import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.extensions import db
from app.models import DichVu

MIGRATION = Path(__file__).resolve().parents[1] / 'migrations' / 'versions' / '20261223_0041_service_health_advice.py'


def _migration():
    spec = importlib.util.spec_from_file_location('service_health_advice', MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_admin_saves_limits_and_lists_the_advice(app, client, admin_auth_headers):
    created = client.post('/api/admin/services', headers=admin_auth_headers,
                          data=dict(tendv='Peel thử', gia='100000', health_advice='  Không phù hợp khi mang thai.  '))
    assert created.status_code == 201, created.json
    madv = created.json['madv']
    with app.app_context():
        assert db.session.get(DichVu, madv).health_advice == 'Không phù hợp khi mang thai.'

    too_long = client.put(f'/api/admin/services/{madv}', headers=admin_auth_headers, data=dict(health_advice='x' * 2001))
    assert too_long.status_code == 400 and '2.000' in too_long.json['msg']
    assert client.put(f'/api/admin/services/{madv}', headers=admin_auth_headers, data=dict(tendv='Peel thử')).status_code == 200
    with app.app_context():
        assert db.session.get(DichVu, madv).health_advice == 'Không phù hợp khi mang thai.'  # untouched when not sent

    listed = {s['madv']: s for s in client.get('/api/admin/services', headers=admin_auth_headers).json}
    assert listed[madv]['health_advice'] == 'Không phù hợp khi mang thai.'
    assert client.put(f'/api/admin/services/{madv}', headers=admin_auth_headers, data=dict(health_advice=' ')).status_code == 200
    with app.app_context():
        assert db.session.get(DichVu, madv).health_advice is None


def test_customer_service_detail_shows_the_advice(app, client):
    with app.app_context():
        service = DichVu(tendv='Xông hơi', gia=100000, active=True, health_advice='Không phù hợp với người đang mang thai.')
        db.session.add(service)
        db.session.commit()
        madv = service.madv
    body = client.get(f'/api/services/{madv}').json
    assert body['service']['health_advice'] == 'Không phù hợp với người đang mang thai.'
    script = (Path(__file__).resolve().parents[1] / 'app/static/js/customers/service-detail.js').read_text(encoding='utf-8')
    assert 'Lời khuyên sức khỏe' in script and 'esc(service.health_advice)' in script


def test_migration_fills_every_service_by_name_and_keeps_existing_advice():
    module = _migration()
    assert all(text.strip() for text in module.ADVICE.values()) and len(module.ADVICE) >= 78
    assert module._key('Gội Đầu  thư-giản!') == module._key('gội đầu thư giản') == 'goi dau thu gian'
    engine = sa.create_engine('sqlite://')
    with engine.begin() as connection:
        connection.execute(sa.text('CREATE TABLE dichvu (madv INTEGER PRIMARY KEY, tendv TEXT)'))
        connection.execute(sa.text("INSERT INTO dichvu VALUES (1, 'MASSAGE BẦU THƯ GIÃN VÀ GIẢM PHÙ NỀ'), (2, 'Dịch vụ mới trên production')"))
        module.op = Operations(MigrationContext.configure(connection))
        module.upgrade()
        rows = dict(connection.execute(sa.text('SELECT madv, health_advice FROM dichvu')).all())
    assert rows[1] == module.ADVICE['Massage Bầu Thư Giãn và Giảm Phù Nề'] and 'mẹ bầu' in rows[1]
    assert rows[2] == module.GENERAL
