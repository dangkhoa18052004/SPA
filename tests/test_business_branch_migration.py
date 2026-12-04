"""Business attribution migration preserves legacy data and can be reversed."""
import importlib.util
from pathlib import Path
from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa


def test_business_branch_migration_is_additive_and_reversible():
    path = Path(__file__).resolve().parents[1] / 'migrations/versions/20261204_0037_business_branches.py'
    spec = importlib.util.spec_from_file_location('business_branches', path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine('sqlite://')
    with engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE branch (id INTEGER PRIMARY KEY)')
        conn.exec_driver_sql('INSERT INTO branch VALUES (1)')
        for table in migration.TABLES:
            conn.exec_driver_sql(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY, amount NUMERIC)')
            conn.exec_driver_sql(f'INSERT INTO {table} VALUES (1, 123456)')
        with Operations.context(MigrationContext.configure(conn)):
            migration.upgrade()
        for table in migration.TABLES:
            assert conn.exec_driver_sql(f'SELECT amount, branch_id FROM {table}').one() == (123456, None)
            assert sa.inspect(conn).get_foreign_keys(table)[0]['referred_table'] == 'branch'
            conn.exec_driver_sql(f'UPDATE {table} SET branch_id = 1')
        with Operations.context(MigrationContext.configure(conn)):
            migration.downgrade()
        for table in migration.TABLES:
            assert conn.exec_driver_sql(f'SELECT amount FROM {table}').scalar_one() == 123456
            assert 'branch_id' not in {c['name'] for c in sa.inspect(conn).get_columns(table)}
