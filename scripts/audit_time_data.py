"""Read-only timestamp population counts, without row values, IDs or timezone guesses."""
import argparse
import json
from pathlib import Path
import sys

from sqlalchemy import DateTime, create_engine, func, inspect, select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def population_report(connection, metadata):
    inspector = inspect(connection)
    actual = set(inspector.get_table_names())
    tables = []
    for table in sorted(metadata.tables.values(), key=lambda t: t.name):
        times = [c for c in table.columns if isinstance(c.type, DateTime)]
        if not times or table.name not in actual:
            continue
        actual_columns = {c['name'] for c in inspector.get_columns(table.name)}
        times = [c for c in times if c.name in actual_columns]
        row = connection.execute(select(func.count(), *(func.count(c) for c in times)).select_from(table)).one()
        tables.append(dict(table=table.name, rows=row[0],
                           populated={column.name: row[i+1] for i, column in enumerate(times)}))
    partitions = []
    if 'thelieutrinhitem' in actual:
        table = metadata.tables['thelieutrinhitem']
        if 'source_type' in {c['name'] for c in inspector.get_columns(table.name)}:
            partitions = [dict(source_type=source, rows=count) for source, count in connection.execute(
                select(table.c.source_type, func.count()).group_by(table.c.source_type))]
    return dict(tables=tables, treatment_item_sources=partitions,
                provenance='Owner confirmed historical import/manual SQL origin is unknown. Counts do not establish timezone.',
                limits='No timestamp values/customer rows/IDs emitted. No inference from hour-of-day. No backfill applied.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    from app.config import Config
    from app.extensions import db
    import app.models  # noqa: F401
    engine = create_engine(Config.SQLALCHEMY_DATABASE_URI)
    try:
        with engine.connect() as connection:
            if connection.dialect.name == 'postgresql':
                connection.exec_driver_sql('SET TRANSACTION READ ONLY')
            elif connection.dialect.name == 'sqlite':
                connection.exec_driver_sql('PRAGMA query_only = ON')
            report = population_report(connection, db.metadata)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        filled = sum(value > 0 for t in report['tables'] for value in t['populated'].values())
        print(f"Read-only audit: {len(report['tables'])} tables with time columns; {filled} non-empty timestamp columns; {args.output}")
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
