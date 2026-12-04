"""Restore a PostgreSQL archive into a disposable loopback cluster and test migration.

Never reads DATABASE_URL or connects to the running business database.
"""
import argparse
import json
import hashlib
import time
import os
from pathlib import Path
import socket
import subprocess
import sys
from uuid import uuid4
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TABLES = ('khachhang', 'lichhen', 'hoadon', 'thanhtoan', 'goidichvupurchase', 'commission_entry', 'attendance_session', 'payroll_period', 'payroll_line')


def snapshot(engine):
    with engine.connect() as conn:
        counts = {name: conn.execute(text(f'SELECT COUNT(*) FROM {name}')).scalar() for name in TABLES}
        counts['service_receipts'] = str(conn.execute(text('SELECT COALESCE(SUM(sotien),0) FROM thanhtoan')).scalar())
        counts['locked_payroll'] = str(conn.execute(text("SELECT COALESCE(SUM(l.net),0) FROM payroll_line l JOIN payroll_period p ON p.id=l.period_id WHERE p.status='LOCKED'")).scalar())
        fingerprints = {}
        for table, columns, order in (
            ('khachhang', 'makh,matkhau,trangthai', 'makh'),
            ('nhanvien', 'manv,matkhau,trangthai,role', 'manv'),
            ('lichhen', 'malh,makh,manv,ngaygio,trangthai', 'malh'),
            ('hoadon', 'mahd,makh,tongtien,trangthai', 'mahd')):
            digest = hashlib.sha256()
            for row in conn.execute(text(f'SELECT {columns} FROM {table} ORDER BY {order}')):
                digest.update(json.dumps(list(row), default=str, ensure_ascii=False).encode('utf-8'))
                digest.update(b'\n')
            fingerprints[table] = digest.hexdigest()
        counts['business_fingerprints'] = fingerprints
        return counts


def main():
    started_at = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--postgres-bin', type=Path, default=Path(r'C:\Program Files\PostgreSQL\17\bin'))
    parser.add_argument('--preserve-staff-tables', action='store_true')
    args = parser.parse_args()
    archive = args.archive.resolve(strict=True)
    directory = ROOT / '.test-tmp' / ('restore-drill-' + uuid4().hex[:10]); directory.mkdir(parents=True)
    suffix = '.exe' if os.name == 'nt' else ''
    binary = lambda name: args.postgres_bin / (name + suffix)
    if not binary('initdb').is_file(): parser.error('PostgreSQL initdb not found; specify --postgres-bin')
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0)); port = listener.getsockname()[1]
    data = directory / 'data'
    options = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    def run(values):
        command_log = directory / 'commands.log'
        with command_log.open('a', encoding='utf-8') as log:
            result = subprocess.run([str(v) for v in values], stdout=log, stderr=log, timeout=180, **options)
        if result.returncode:
            details = []
            for path in (command_log, directory / 'server.log'):
                if path.is_file():
                    details.append(f'{path.name}:\n{path.read_text(encoding="utf-8", errors="replace")[-8000:]}')
            raise RuntimeError(f'Restore drill command {Path(values[0]).name} failed (exit {result.returncode}); '
                               f'see {command_log}\n' + '\n'.join(details))
    started = False
    engine = app = None
    try:
        run([binary('initdb'), '-D', data, '-A', 'trust', '-U', 'binspa_restore', '--no-locale', '--encoding=UTF8'])
        # All clients use loopback TCP; avoid distro socket directories owned by postgres.
        run([binary('pg_ctl'), '-D', data, '-l', directory / 'server.log', '-o',
             f'-h 127.0.0.1 -p {port} -c unix_socket_directories=', '-w', 'start']); started = True
        url = f'postgresql://binspa_restore@127.0.0.1:{port}/postgres'
        run([binary('pg_restore'), '--no-owner', '--no-privileges', '--exit-on-error', '-d', url, archive])
        engine = create_engine(url)
        before = snapshot(engine)
        from app import create_app
        app = create_app(dict(TESTING=True, APP_ENV='testing', SQLALCHEMY_DATABASE_URI=url,
            SECRET_KEY='restore-drill', JWT_SECRET_KEY='restore-drill-only-at-least-32-characters',
            GEMINI_API_KEY='', SEPAY_POLL_ENABLED=False, BI_REPORTS_ENABLED=False,
            OBSERVABILITY_ENABLED=False, AUTH_RATE_LIMIT_ENABLED=False))
        command = ['db', 'upgrade'] + (['--tag', 'preserve_staff_security'] if args.preserve_staff_tables else [])
        result = app.test_cli_runner().invoke(args=command)
        (directory / 'migration.log').write_text(result.output, encoding='utf-8')
        if result.exit_code: raise RuntimeError('Restored database did not migrate; see migration.log')
        after = snapshot(engine)
        if before != after: raise AssertionError('Business data changed during migration on restored copy')
        with engine.connect() as conn: revision = conn.execute(text('SELECT version_num FROM alembic_version')).scalar()
        result = dict(archive=archive.name, restored=True, migration_revision=revision, business_data_preserved=True,
                      elapsed_seconds=round(time.monotonic()-started_at, 2), counts=after)
        (directory / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(dict(restored=True, migration_revision=revision, business_data_preserved=True, artifacts=str(directory))))
    finally:
        if engine: engine.dispose()
        if app:
            from app.extensions import db
            with app.app_context(): db.session.remove(); db.engine.dispose()
        if started: run([binary('pg_ctl'), '-D', data, '-m', 'fast', '-w', 'stop'])


if __name__ == '__main__': main()
