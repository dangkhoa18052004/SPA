"""Read-only model/schema audit; emits structural metadata, never customer rows."""
import argparse
import json
import re
from pathlib import Path
import sys

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def audit_schema(connection, metadata):
    inspector = inspect(connection)
    names = inspector.get_table_names()
    expected = set(metadata.tables)
    differences = compare_metadata(MigrationContext.configure(connection, opts={
        'compare_type': True, 'compare_server_default': False}), metadata)
    tables = []
    for name in sorted(names):
        if name == 'alembic_version':
            continue
        tables.append(dict(name=name, in_models=name in expected,
            columns=[dict(name=c['name'], type=str(c['type']), nullable=c['nullable'])
                     for c in inspector.get_columns(name)],
            primary_key=inspector.get_pk_constraint(name),
            foreign_keys=inspector.get_foreign_keys(name),
            indexes=inspector.get_indexes(name), unique_constraints=inspector.get_unique_constraints(name),
            check_constraints=inspector.get_check_constraints(name)))
    revision = connection.execute(text('SELECT version_num FROM alembic_version')).scalars().all() if 'alembic_version' in names else []
    return dict(dialect=connection.dialect.name, revisions=revision,
                model_tables=len(expected), database_tables=len(tables),
                missing_tables=sorted(expected-set(names)), extra_tables=sorted(set(names)-expected-{'alembic_version'}),
                differences=[re.sub(r' at 0x[0-9a-fA-F]+', '', str(d)) for d in differences], tables=tables,
                limits='Structural audit only; server defaults and historical data semantics require separate review.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    from app.config import Config
    from app.extensions import db
    import app.models  # noqa: F401; register all business models
    engine = create_engine(Config.SQLALCHEMY_DATABASE_URI)
    try:
        with engine.connect() as connection:
            if connection.dialect.name == 'postgresql':
                connection.exec_driver_sql('SET TRANSACTION READ ONLY')
            elif connection.dialect.name == 'sqlite':
                connection.exec_driver_sql('PRAGMA query_only = ON')
            report = audit_schema(connection, db.metadata)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')
        print(f"Read-only audit: {report['database_tables']} tables, {len(report['differences'])} structural differences; {args.output}")
        return 1 if report['differences'] else 0
    finally:
        engine.dispose()


if __name__ == '__main__':
    raise SystemExit(main())
