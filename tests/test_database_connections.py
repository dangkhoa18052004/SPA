import os

import pytest
from sqlalchemy import text
from app import create_app
from app.config import database_engine_options
from app.extensions import db


def test_postgres_defaults_preserve_explicit_pool_and_driver_settings():
    original = {'pool_recycle': 60, 'connect_args': {'options': '-csearch_path=isolated'}}
    actual = database_engine_options('postgresql://localhost/test', original)
    assert actual == {'pool_recycle': 60, 'pool_pre_ping': True,
                      'connect_args': {'options': '-csearch_path=isolated', 'connect_timeout': 10}}
    assert original == {'pool_recycle': 60, 'connect_args': {'options': '-csearch_path=isolated'}}
    assert database_engine_options('sqlite://') == {}
    assert database_engine_options('postgresql+pg8000://localhost/test')['pool_pre_ping'] is True
    assert 'connect_args' not in database_engine_options('postgresql+pg8000://localhost/test')


def test_closed_pooled_connection_is_replaced_without_retrying_a_transaction():
    url = os.environ.get('TEST_LOYALTY_POSTGRES_URL')
    if not url:
        pytest.skip('Requires isolated TEST_LOYALTY_POSTGRES_URL')
    application = create_app(dict(TESTING=True, APP_ENV='testing', SQLALCHEMY_DATABASE_URI=url,
        SECRET_KEY='connection-fixture', JWT_SECRET_KEY='connection-fixture-jwt',
        SQLALCHEMY_ENGINE_OPTIONS={'pool_size': 1, 'max_overflow': 0}, SEPAY_POLL_ENABLED=False))
    with application.app_context():
        try:
            with db.engine.connect() as connection:
                old = connection.connection.driver_connection
                assert connection.execute(text('SELECT 1')).scalar() == 1
            old.close()
            with db.engine.connect() as connection:
                assert connection.connection.driver_connection is not old
                assert connection.execute(text('SELECT 1')).scalar() == 1
        finally:
            db.session.remove()
            db.engine.dispose()
