"""Run migrations with a direct Neon session, separate from the web pooler."""
import os
import argparse
from pathlib import Path
import sys

from dotenv import load_dotenv
from sqlalchemy.engine import make_url
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-revision', required=True, help='Exact existing revision, or empty for a new database.')
    parser.add_argument('--database-name', required=True, help='Confirm the database name; never pass a connection string here.')
    args = parser.parse_args(argv)
    load_dotenv(ROOT / '.env')
    value = os.environ.get('MIGRATION_DATABASE_URL') or os.environ.get('DATABASE_URL')
    if not value:
        raise RuntimeError('DATABASE_URL is required for migrations')
    url = make_url(value.replace('postgres://', 'postgresql://', 1))
    if url.database != args.database_name:
        raise RuntimeError('Migration database name does not match the confirmed target')
    if url.host and url.host.endswith('.neon.tech') and '-pooler.' in url.host:
        url = url.set(host=url.host.replace('-pooler.', '.'))
    os.environ['DATABASE_URL'] = url.render_as_string(hide_password=False)
    engine = create_engine(url, pool_pre_ping=True)
    from detect_db_revision import detect
    try:
        with engine.connect() as lock:
            is_postgres = engine.dialect.name == 'postgresql'
            if is_postgres:
                if not lock.execute(text('SELECT pg_try_advisory_lock(1201202601)')).scalar_one():
                    raise RuntimeError('Another migration runner holds the database lock')
                lock.commit()
            try:
                state, revision = detect(engine)
                if state not in ('empty', 'managed') or (revision or 'empty') != args.expected_revision:
                    raise RuntimeError('Unrecognized schema or unexpected current revision; review before migration')
                from app import create_app
                from flask_migrate import upgrade
                with create_app().app_context():
                    preserve = os.environ.get('PRESERVE_LEGACY_SECURITY_TABLES', '').lower() == 'true'
                    upgrade(directory=str(ROOT / 'migrations'), tag='preserve_staff_security' if preserve else None)
                print(f'Migration completed: {args.expected_revision} -> {detect(engine)[1]}')
            finally:
                if is_postgres:
                    lock.execute(text('SELECT pg_advisory_unlock(1201202601)'))
                    lock.commit()
    finally:
        engine.dispose()


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        # SQLAlchemy/provider exceptions may contain URLs or SQL parameters.
        print(f'Migration stopped ({type(error).__name__}); target and revision must be reviewed.', file=sys.stderr)
        sys.exit(1)
