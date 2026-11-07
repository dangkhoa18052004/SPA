"""Repair imported baseline indexes on isolated SQLite/PostgreSQL only."""
import importlib.util

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from sqlalchemy import inspect, text
from test_loyalty_migration import migration_engine


def migration(connection, monkeypatch):
    spec = importlib.util.spec_from_file_location('appointment_index_repair',
        'migrations/versions/20261107_0029_restore_appointment_indexes.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'op', Operations(MigrationContext.configure(connection)))
    return module


@pytest.mark.parametrize('present', [0, 1, 2])
def test_repairs_missing_indexes_and_preserves_rows_and_baseline_on_downgrade(migration_engine, monkeypatch, present):
    with migration_engine.begin() as connection:
        connection.execute(text('CREATE TABLE lichhen (malh INTEGER PRIMARY KEY, manv INTEGER, ngaygio TIMESTAMP NOT NULL)'))
        connection.execute(text("INSERT INTO lichhen VALUES (1, 7, '2026-11-07 00:30:00')"))
        connection.execute(text('CREATE INDEX ix_lichhen_manv_ngaygio ON lichhen (manv, ngaygio)'))
        names = ['ix_lichhen_manv', 'ix_lichhen_ngaygio']
        columns = ['manv', 'ngaygio']
        for name, column in list(zip(names, columns))[:present]:
            connection.execute(text(f'CREATE INDEX {name} ON lichhen ({column})'))
        before = connection.execute(text('SELECT * FROM lichhen')).all()
        module = migration(connection, monkeypatch)
        module.upgrade()
        module.upgrade()  # Replaying a conservatively stamped schema is safe.
        indexes = {i['name']: i for i in inspect(connection).get_indexes('lichhen')}
        assert set(indexes) == {*names, 'ix_lichhen_manv_ngaygio'}
        assert all(indexes[name]['column_names'] == [column] and not indexes[name]['unique']
                   for name, column in zip(names, columns))
        module.downgrade()
        assert {i['name'] for i in inspect(connection).get_indexes('lichhen')} == set(indexes)
        assert connection.execute(text('SELECT * FROM lichhen')).all() == before


def test_conflicting_index_name_requires_review_before_any_ddl(migration_engine, monkeypatch):
    with migration_engine.begin() as connection:
        connection.execute(text('CREATE TABLE lichhen (malh INTEGER PRIMARY KEY, manv INTEGER, ngaygio TIMESTAMP)'))
        connection.execute(text('CREATE INDEX ix_lichhen_manv ON lichhen (ngaygio)'))
        with pytest.raises(RuntimeError, match='differs from the baseline'):
            migration(connection, monkeypatch).upgrade()
        assert {i['name'] for i in inspect(connection).get_indexes('lichhen')} == {'ix_lichhen_manv'}
