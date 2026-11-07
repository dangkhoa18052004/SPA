from datetime import timedelta

import pytest
from sqlalchemy import event

from app.extensions import db
from app.models import GoiDichVuPurchase, TheLieuTrinh, TheLieuTrinhItem, LieuTrinhUsage
from app.services import package_service as service
from test_phase4_packages_care import package_data, activate  # noqa: F401


@pytest.fixture
def long_treatment_history(app, client, customer_auth_headers, admin_auth_headers, package_data):
    record_id = activate(client, customer_auth_headers, admin_auth_headers, package_data)
    with app.app_context():
        original = db.session.get(TheLieuTrinh, record_id)
        original_purchase = original.purchase
        for _ in range(204):
            purchase = GoiDichVuPurchase(magoi=original.magoi, makh=original.makh, amount=1200000,
                payable_amount=1200000, status='paid', payment_method='cash',
                snapshot_json=original_purchase.snapshot_json, created_at=original.purchased_at,
                paid_at=original.purchased_at)
            db.session.add(purchase)
            db.session.flush()
            record = TheLieuTrinh(makh=original.makh, magoi=original.magoi, purchase_id=purchase.id,
                purchased_at=original.purchased_at, activated_at=original.activated_at,
                expires_at=original.expires_at, status='active')
            db.session.add(record)
            db.session.flush()
            db.session.add(TheLieuTrinhItem(mathe=record.mathe, madv=package_data['service'],
                total_sessions=3, unit_value_snapshot=400000, regular_price_snapshot=500000))
        db.session.commit()
    return record_id


@pytest.mark.parametrize('endpoint,key,id_key', [
    ('/api/admin/packages/treatments?status=active', 'treatments', 'mathe'),
    ('/api/admin/packages/purchases?', 'purchases', 'id'),
    ('/api/admin/package-sales?', 'purchases', 'id'),
])
def test_history_over_200(client, admin_auth_headers, long_treatment_history, endpoint, key, id_key):
    first = client.get(endpoint, headers=admin_auth_headers)
    assert first.status_code == 200, first.json
    page = first.json
    assert len(page[key]) == 200 and page['has_more']
    second = client.get(endpoint + '&before_id=' + str(page['next_before_id']), headers=admin_auth_headers).json
    assert len(second[key]) == 5 and not second['has_more'] and second['next_before_id'] is None
    ids = [r[id_key] for r in page[key] + second[key]]
    assert len(set(ids)) == 205 and ids == sorted(ids, reverse=True)


@pytest.mark.parametrize('endpoint,key', [('/api/admin/packages/treatments?status=active', 'treatments'),
    ('/api/admin/packages/purchases', 'purchases'), ('/api/admin/package-sales', 'purchases')])
def test_page_avoids_per_row_queries(app, client, admin_auth_headers, long_treatment_history, endpoint, key):
    statements = []
    def capture(*args):
        statements.append(args[2])
    with app.app_context():
        event.listen(db.engine, 'before_cursor_execute', capture)
        try:
            response = client.get(endpoint, headers=admin_auth_headers)
        finally:
            event.remove(db.engine, 'before_cursor_execute', capture)
    assert response.status_code == 200, response.json
    assert len(response.json[key]) == 200
    assert len(statements) < 15, f'{len(statements)} SQL statements for one bounded page'
    assert all('anhgoi' not in sql and 'anhdichvu' not in sql for sql in statements)


def test_missing_snapshot_images_are_batched(app, client, admin_auth_headers, long_treatment_history):
    with app.app_context():
        for purchase in GoiDichVuPurchase.query.all():
            purchase.snapshot_json = {k: v for k, v in purchase.snapshot_json.items() if k != 'image_url'}
        db.session.commit()
        statements = []
        def capture(*args):
            statements.append(args[2])
        event.listen(db.engine, 'before_cursor_execute', capture)
        try:
            response = client.get('/api/admin/packages/treatments', headers=admin_auth_headers)
        finally:
            event.remove(db.engine, 'before_cursor_execute', capture)
    assert response.status_code == 200
    assert len(response.json['treatments']) == 200
    assert len(statements) < 15
    assert all(row['image_url'] == '/static/images/default-package.svg' for row in response.json['treatments'])


def test_sql_status_matches_detail_with_gifts(app, client, admin_auth_headers, long_treatment_history):
    with app.app_context():
        original = db.session.get(TheLieuTrinh, long_treatment_history)
        original.status = 'expired'
        original.expires_at = service.local_now() - timedelta(days=2)
        gift = TheLieuTrinhItem(mathe=original.mathe, madv=original.items[0].madv, source_type='gift',
            total_sessions=1, unit_value_snapshot=0, regular_price_snapshot=500000,
            valid_from=service.local_now() - timedelta(days=1), expires_at=None)
        db.session.add(gift)
        db.session.commit()
        expected = {r.mathe: service.serialize_treatment(r)['status'] for r in TheLieuTrinh.query.all()}
    for status in ('active', 'used_up', 'expired', 'cancelled'):
        page = client.get('/api/admin/packages/treatments?status=' + status, headers=admin_auth_headers).json
        rows = page['treatments']
        if page['has_more']:
            rows += client.get('/api/admin/packages/treatments?status=' + status + '&before_id=' +
                               str(page['next_before_id']), headers=admin_auth_headers).json['treatments']
        assert {r['mathe'] for r in rows} == {id for id, value in expected.items() if value == status}


@pytest.mark.parametrize('cursor', ['', 'abc', '0', '-1', '1.5', '2147483648'])
@pytest.mark.parametrize('endpoint', ['/api/admin/packages/treatments', '/api/admin/packages/purchases', '/api/admin/package-sales'])
def test_invalid_cursor_returns_400(client, admin_auth_headers, endpoint, cursor):
    assert client.get(endpoint + '?before_id=' + cursor, headers=admin_auth_headers).status_code == 400


@pytest.mark.parametrize('action', ['confirm', 'complete'])
def test_retired_alias_never_changes_appointment(app, client, admin_auth_headers, package_data, action):
    # Even a forged/absent token cannot reach the old optional-JWT write handler.
    for headers in ({}, admin_auth_headers):
        response = client.post('/api/appointments/999/' + action, headers=headers)
        assert response.status_code == 410 and not response.json['success']


def test_retired_post_care_has_no_side_effect(client, admin_auth_headers):
    response = client.put('/api/admin/packages/services/1/post-care', json={'instructions': 'obsolete'}, headers=admin_auth_headers)
    assert response.status_code == 410


@pytest.mark.parametrize('body', [[], ['unexpected'], True, 'invalid'])
def test_package_writes_reject_non_object_json(client, admin_auth_headers, customer_auth_headers, body):
    for endpoint, headers in [('/api/packages/1/purchase', customer_auth_headers),
                              ('/api/admin/package-sales', admin_auth_headers),
                              ('/api/admin/packages/purchases/1/confirm-payment', admin_auth_headers)]:
        response = client.post(endpoint, json=body, headers=headers)
        assert response.status_code == 400 and response.json['success'] is False, (endpoint, response.json)


@pytest.mark.parametrize('endpoint', ['/api/admin/packages/treatments', '/api/admin/package-sales'])
def test_unknown_history_status_returns_400(client, admin_auth_headers, endpoint):
    response = client.get(endpoint + '?status=unknown', headers=admin_auth_headers)
    assert response.status_code == 400 and not response.json['success']
