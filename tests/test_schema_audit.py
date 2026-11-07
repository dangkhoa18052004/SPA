from app.extensions import db
from scripts.audit_schema import audit_schema
from scripts.audit_time_data import population_report


def test_structural_audit_reports_constraints_without_customer_data(app):
    with app.app_context(), db.engine.connect() as connection:
        report = audit_schema(connection, db.metadata)
        assert not report['differences'] and not report['missing_tables'] and not report['extra_tables']
        assert report['model_tables'] == report['database_tables'] == len(db.metadata.tables)
        tables = {t['name']: t for t in report['tables']}
        gift = tables['thelieutrinhitem']
        assert any(c['name'] == 'gift_request_key' for c in gift['columns'])
        assert any(i['name'] == 'uq_thelieutrinhitem_gift_request_key' and i['unique'] for i in gift['indexes'])
        assert any(fk['referred_table'] == 'thelieutrinh' for fk in gift['foreign_keys'])
        assert tables['lichhen']['primary_key']['constrained_columns'] == ['malh']
        assert 'rows' not in tables['khachhang']


def test_time_population_is_counts_only(app):
    with app.app_context(), db.engine.connect() as connection:
        report = population_report(connection, db.metadata)
        customer = next(t for t in report['tables'] if t['table'] == 'khachhang')
        assert customer['rows'] > 0 and customer['populated']['ngaytao'] > 0
        assert set(customer) == {'table', 'rows', 'populated'}
        assert all(isinstance(value, int) for t in report['tables'] for value in t['populated'].values())
        assert report['treatment_item_sources'] == []
        assert 'unknown' in report['provenance']
