"""Run migrations with a direct Neon session, separate from the web pooler."""
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main():
    load_dotenv(ROOT / '.env')
    value = os.environ.get('MIGRATION_DATABASE_URL') or os.environ.get('DATABASE_URL')
    if not value:
        raise RuntimeError('DATABASE_URL is required for migrations')
    url = make_url(value.replace('postgres://', 'postgresql://', 1))
    if url.host and url.host.endswith('.neon.tech') and '-pooler.' in url.host:
        url = url.set(host=url.host.replace('-pooler.', '.'))
    os.environ['DATABASE_URL'] = url.render_as_string(hide_password=False)
    from app import create_app
    from flask_migrate import upgrade
    with create_app().app_context():
        preserve = os.environ.get('PRESERVE_LEGACY_SECURITY_TABLES', '').lower() == 'true'
        upgrade(directory=str(ROOT / 'migrations'), tag='preserve_staff_security' if preserve else None)


if __name__ == '__main__':
    main()
