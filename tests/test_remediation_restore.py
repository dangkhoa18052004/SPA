"""Real pg_dump/pg_restore on synthetic data and disposable loopback databases."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from test_fresh_migration import make_app, _cli, _head  # noqa: F401


def test_synthetic_backup_restore_and_auth_sync_migrations(make_app):
    base = os.environ.get('TEST_LOYALTY_POSTGRES_URL')
    if not base:
        pytest.skip('Disposable PostgreSQL runner required for real archive restore')
    binary = shutil.which('pg_dump') or r'C:\Program Files\PostgreSQL\17\bin\pg_dump.exe'
    if not Path(binary).is_file():
        pytest.fail('pg_dump is required for the restore gate')
    root = Path(__file__).resolve().parents[1]
    directory = root / '.test-tmp' / ('synthetic-archive-' + uuid4().hex)
    directory.mkdir(parents=True)
    database = 'restore_source_' + uuid4().hex[:12]
    admin = create_engine(base, isolation_level='AUTOCOMMIT')
    engine = None
    try:
        with admin.connect() as connection:
            connection.execute(text(f'CREATE DATABASE {database}'))
        url = admin.url.set(database=database).render_as_string(hide_password=False)
        app = make_app(url)
        _cli(app, 'upgrade', '20261129_0033')
        engine = create_engine(url)
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO khachhang(makh,hoten,taikhoan,matkhau,trangthai) VALUES(42,'Synthetic customer','restore-test','synthetic-preserved-hash','active')"))
            connection.execute(text("INSERT INTO lichhen(malh,makh,ngaygio,trangthai) VALUES(42,42,'2026-12-01 09:00:00','confirmed')"))
        archive = directory / 'synthetic.dump'
        with (directory / 'dump.log').open('w', encoding='utf-8') as log:
            dump = subprocess.run([binary, '--format=custom', '--file', str(archive), url], stdout=log, stderr=log, timeout=60)
        assert dump.returncode == 0
        env = dict(os.environ, PYTHON_DOTENV_DISABLED='1', PYTHONUTF8='1')
        migration_env = dict(env, DATABASE_URL=url, MIGRATION_DATABASE_URL='', APP_ENV='testing', RENDER='false',
            SECRET_KEY='migration-guard-test', JWT_SECRET_KEY='migration-guard-test-only-at-least-32-chars')
        def migrate(target, revision):
            return subprocess.run([sys.executable, 'scripts/upgrade_database.py', '--database-name', target,
                '--expected-revision', revision], cwd=root, env=migration_env,
                capture_output=True, text=True, encoding='utf-8', timeout=60)
        assert migrate('wrong-database', '20261129_0033').returncode != 0
        assert migrate(database, 'wrong-revision').returncode != 0
        with engine.connect() as lock:
            lock.execute(text('SELECT pg_advisory_lock(1201202601)'))
            lock.commit()
            try:
                assert migrate(database, '20261129_0033').returncode != 0
            finally:
                lock.execute(text('SELECT pg_advisory_unlock(1201202601)'))
                lock.commit()
        migrated = migrate(database, '20261129_0033')
        (directory / 'release-migration.log').write_text(migrated.stdout + migrated.stderr, encoding='utf-8')
        assert migrated.returncode == 0, f'See {directory / "release-migration.log"}'
        with engine.connect() as connection:
            assert connection.execute(text('SELECT auth_version FROM khachhang WHERE makh=42')).scalar_one() == 1
        restored = subprocess.run([sys.executable, 'scripts/verify_backup_restore.py', str(archive),
            '--postgres-bin', str(Path(binary).parent)], cwd=root, env=env, capture_output=True, text=True, encoding='utf-8', timeout=180)
        (directory / 'restore.log').write_text(restored.stdout + restored.stderr, encoding='utf-8')
        assert restored.returncode == 0, (f'Restore drill failed; see {directory / "restore.log"}\n'
                                        f'{restored.stdout}\n{restored.stderr}')
        result = json.loads(restored.stdout.strip().splitlines()[-1])
        assert result['restored'] and result['business_data_preserved']
        assert result['migration_revision'] == _head()
    finally:
        if engine:
            engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS {database} WITH (FORCE)'))
        admin.dispose()
