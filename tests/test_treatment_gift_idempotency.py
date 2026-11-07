"""Durable gift replay, payload conflicts, migration and real concurrent connections."""
from datetime import timedelta
import importlib.util
from unittest.mock import patch

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text, inspect
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import DichVu, KhachHang, NhanVien, TheLieuTrinhItem
from app.services import package_service as ps
from test_phase4_packages_care import package_data, activate
from test_loyalty_concurrency import concurrent_app, race
from test_loyalty_migration import migration_engine


@pytest.fixture
def treatment(client, customer_auth_headers, admin_auth_headers, package_data):
    return activate(client, customer_auth_headers, admin_auth_headers, package_data)


def grant(client, headers, record, service, key='gift-request-123', **extra):
    body = dict(madv=service, quantity=1)
    body.update(extra)
    return client.post(f'/api/admin/packages/treatments/{record}/gifts',
                       headers={**headers, 'Idempotency-Key': key},
                       json=body)


@pytest.mark.parametrize('expiry', [{}, {'validity_days': 30}, {'expires_at': '2099-12-31'}])
def test_replay_survives_next_day_without_recomputing_expiry(app, client, admin_auth_headers, package_data, treatment, expiry):
    first = grant(client, admin_auth_headers, treatment, package_data['service'], **expiry)
    assert first.status_code == 201 and first.json['replayed'] is False
    tomorrow = ps.local_now() + timedelta(days=1)
    with patch.object(ps, 'local_now', return_value=tomorrow):
        replay = grant(client, admin_auth_headers, treatment, package_data['service'], **expiry)
    assert replay.status_code == 200 and replay.json['replayed'] is True
    assert replay.json['item_id'] == first.json['item_id']
    with app.app_context():
        assert TheLieuTrinhItem.query.filter_by(source_type='gift').count() == 1


def test_changed_payload_and_header_mismatch_are_conflicts(client, admin_auth_headers, package_data, treatment):
    assert grant(client, admin_auth_headers, treatment, package_data['service']).status_code == 201
    assert grant(client, admin_auth_headers, treatment, package_data['service'], quantity=2).status_code == 409
    assert grant(client, admin_auth_headers, treatment, package_data['service'], gift_note='changed').status_code == 409
    assert grant(client, admin_auth_headers, treatment, package_data['service'], idempotency_key='different-key').status_code == 400
    assert grant(client, admin_auth_headers, treatment, package_data['service'], key='new-gift-key').status_code == 201


@pytest.mark.parametrize('key', ['', 'short', 'x' * 65, 'contains spaces', '<script>'])
def test_invalid_key_cannot_create_a_gift(client, admin_auth_headers, package_data, treatment, key):
    assert grant(client, admin_auth_headers, treatment, package_data['service'], key=key).status_code == 400


def test_body_key_compatibility_and_replay_cannot_bypass_permissions(client, admin_auth_headers, customer_auth_headers, package_data, treatment):
    url = f'/api/admin/packages/treatments/{treatment}/gifts'
    body = dict(madv=package_data['service'], quantity=1, idempotency_key='body-request-key')
    assert client.post(url, headers=admin_auth_headers, json=body).status_code == 201
    assert client.post(url, headers=admin_auth_headers, json=body).status_code == 200
    assert client.post(url, headers=customer_auth_headers, json=body).status_code == 403


def test_transaction_rollback_does_not_consume_the_key(app, client, admin_auth_headers, package_data, treatment):
    with app.app_context():
        staff = db.session.get(NhanVien, app.config['TEST_ADMIN_ID'])
        ps.gift_service_once(treatment, dict(madv=package_data['service'], quantity=1), staff, 'rolled-back-key')
        db.session.rollback()
        assert TheLieuTrinhItem.query.filter_by(gift_request_key='rolled-back-key').count() == 0
    assert grant(client, admin_auth_headers, treatment, package_data['service'], key='rolled-back-key').status_code == 201


def test_unique_key_migration_preserves_legacy_rows(migration_engine):
    spec = importlib.util.spec_from_file_location('gift_key_migration', 'migrations/versions/20261107_0028_gift_request_key.py')
    migration = importlib.util.module_from_spec(spec); spec.loader.exec_module(migration)
    with migration_engine.begin() as connection:
        connection.execute(text('CREATE TABLE thelieutrinhitem (id INTEGER PRIMARY KEY, source_type VARCHAR(20))'))
        connection.execute(text("INSERT INTO thelieutrinhitem VALUES (1,'gift'),(2,'package')"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            assert connection.execute(text('SELECT gift_request_key FROM thelieutrinhitem')).all() == [(None,), (None,)]
            connection.execute(text("INSERT INTO thelieutrinhitem VALUES (3,'gift','migration-key')"))
            with pytest.raises(IntegrityError), connection.begin_nested():
                connection.execute(text("INSERT INTO thelieutrinhitem VALUES (4,'gift','migration-key')"))
            migration.downgrade()
        assert connection.execute(text('SELECT id,source_type FROM thelieutrinhitem ORDER BY id')).all() == [(1, 'gift'), (2, 'package'), (3, 'gift')]
        assert 'gift_request_key' not in {c['name'] for c in inspect(connection).get_columns('thelieutrinhitem')}


def test_two_connections_replay_once_and_conflict_across_treatments(concurrent_app):
    app = concurrent_app
    with app.app_context():
        KhachHang.query.update({KhachHang.trangthai: 'active'})
        service = DichVu(tendv='Concurrent gift service', gia=100000, thoiluong=30)
        db.session.add(service); db.session.flush()
        package = ps.save_package(dict(tengoi='Concurrent gift package', giagoi=100000,
            validity_months=1, items=[dict(madv=service.madv, total_sessions=1)]))
        records = []
        for _ in range(2):
            purchase = ps.create_purchase(package.magoi, app.config['RACE_CUSTOMERS'][0], 'cash')
            _, record, _ = ps.confirm_purchase(purchase.id, purchase.amount, method='cash')
            records.append(record.mathe)
        db.session.commit(); service_id = service.madv
    def submit(record):
        with app.test_client() as client:
            return grant(client, app.config['RACE_HEADERS'], record, service_id, key='concurrent-gift-key').status_code
    assert sorted(race(submit, [records[0], records[0]])) == [200, 201]
    assert submit(records[1]) == 409
    with app.app_context():
        assert TheLieuTrinhItem.query.filter_by(source_type='gift').count() == 1
