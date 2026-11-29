"""Expand/rollback changes only the security tables, on SQLite and PostgreSQL."""
from sqlalchemy import create_engine, text, inspect
from test_fresh_migration import db_url, make_app, _cli  # noqa: F401


def test_release_tag_preserves_legacy_tables_for_a_code_rollback(db_url, make_app):
    application = make_app(db_url)
    _cli(application, 'upgrade', '20261107_0029')
    runner = application.test_cli_runner()
    result = runner.invoke(args=['db', 'upgrade', '--tag', 'preserve_staff_security'])
    assert result.exit_code == 0, result.output
    engine = create_engine(db_url)
    with engine.connect() as connection:
        names = set(inspect(connection).get_table_names())
        assert {'staff_mfa', 'staff_recovery_code', 'staff_step_up', 'staff_security_audit', 'stored_upload'} <= names
    # Data migrations can also unwind without recreating tables already retained.
    _cli(application, 'downgrade', '20261107_0029')
    with engine.connect() as connection:
        assert 'staff_mfa' in inspect(connection).get_table_names()
    engine.dispose()


def test_security_upgrade_downgrade_preserves_business_rows(db_url, make_app):
    app = make_app(db_url)
    _cli(app, 'upgrade', '20261015_0022')
    engine = create_engine(db_url)
    with engine.begin() as c:
        c.execute(text("INSERT INTO chucvu (macv,tencv,dongiagio) VALUES (41,'Sentinel',30000)"))
        c.execute(text("INSERT INTO nhanvien (manv,hoten,taikhoan,matkhau,macv,role,trangthai) VALUES (41,'Preserved','sentinel','hash',41,'admin',true)"))
    _cli(app, 'upgrade', '20261015_0023')
    with engine.connect() as c:
        assert c.execute(text('SELECT hoten,matkhau FROM nhanvien WHERE manv=41')).one() == ('Preserved', 'hash')
        assert 'staff_mfa' in inspect(c).get_table_names()
    _cli(app, 'downgrade', '20261015_0022')
    with engine.connect() as c:
        assert c.execute(text('SELECT hoten,matkhau FROM nhanvien WHERE manv=41')).one() == ('Preserved', 'hash')
        assert 'staff_mfa' not in inspect(c).get_table_names()
    _cli(app, 'upgrade')
    engine.dispose()


def test_retire_security_tables_preserves_accounts_and_business(db_url, make_app):
    app = make_app(db_url)
    _cli(app, 'upgrade', '20261107_0029')
    engine = create_engine(db_url)
    retired = {'staff_mfa', 'staff_recovery_code', 'staff_step_up', 'staff_security_audit'}
    with engine.begin() as c:
        c.execute(text("INSERT INTO chucvu (macv,tencv,dongiagio) VALUES (41,'Keep role',30000)"))
        c.execute(text("INSERT INTO nhanvien (manv,hoten,taikhoan,matkhau,macv,role,trangthai) VALUES (41,'Keep account','keep','password-hash',41,'admin',true)"))
        c.execute(text("INSERT INTO staff_mfa (staff_id,secret_ciphertext,generation,last_counter) VALUES (41,'retired-secret',1,20)"))
        c.execute(text("INSERT INTO staff_recovery_code (code_hash,staff_id,generation) VALUES ('code',41,1)"))
        c.execute(text("INSERT INTO staff_step_up (token_hash,staff_id,generation,auth_digest,expires_at) VALUES ('token',41,1,'digest','2030-01-01 00:00:00')"))
        c.execute(text("INSERT INTO staff_security_audit (id,actor_id,action,request_id,created_at) VALUES (1,41,'test','request','2026-11-08 12:00:00')"))
        tables_before = set(inspect(c).get_table_names())
        before = {name: c.execute(text('SELECT * FROM ' + name)).all() for name in tables_before - retired - {'alembic_version'}}
    # Exercise the security retirement boundary independently of later migrations.
    _cli(app, 'upgrade', '20261108_0031')
    with engine.connect() as c:
        assert set(inspect(c).get_table_names()) == tables_before - retired
        assert c.execute(text('SELECT version_num FROM alembic_version')).scalar() == '20261108_0031'
        for name, rows in before.items():
            assert c.execute(text('SELECT * FROM ' + name)).all() == rows
    _cli(app, 'downgrade', '20261107_0029')
    with engine.connect() as c:
        assert retired <= set(inspect(c).get_table_names())
        assert all(c.execute(text('SELECT count(*) FROM ' + n)).scalar() == 0 for n in retired)
        assert c.execute(text('SELECT matkhau FROM nhanvien WHERE manv=41')).scalar() == 'password-hash'
    _cli(app, 'upgrade')
    engine.dispose()
