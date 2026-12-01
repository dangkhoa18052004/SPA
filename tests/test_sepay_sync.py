"""Đồng bộ giao dịch SePay khi webhook không tới máy chủ (mock userapi)."""
from datetime import datetime, timedelta

import pytest

from app.extensions import db
from app.models import HoaDon, ThanhToan, PaymentWebhookEvent, PaymentSyncState
from app.services import sepay_sync_service, package_service as ps


class Resp:
    def __init__(self, transactions, status=200, headers=None):
        self.status_code, self._t = status, transactions
        self.headers = headers or {}

    def json(self):
        return {'status': 200, 'transactions': self._t}


@pytest.fixture(autouse=True)
def provider_clock(monkeypatch):
    from types import SimpleNamespace
    clock = [0.0]
    monkeypatch.setattr(sepay_sync_service, '_last_request_at', None)
    monkeypatch.setattr(sepay_sync_service, 'time', SimpleNamespace(
        monotonic=lambda: clock[0], sleep=lambda delay: clock.__setitem__(0, clock[0] + delay)))
    return clock


def tx(tx_id, content, amount, minutes_ago=1):
    when = ps.local_now() - timedelta(minutes=minutes_ago)
    return {'id': str(tx_id), 'transaction_date': when.strftime('%Y-%m-%d %H:%M:%S'), 'account_number': '000000000000',
            'amount_in': f'{amount}.00', 'amount_out': '0.00', 'transaction_content': content, 'reference_number': 'R'}


@pytest.fixture
def invoice(app, monkeypatch):
    app.config.update(SEPAY_POLL_ENABLED=True, SEPAY_API_KEY='test-sepay-key', VIETQR_ACCOUNT_NO='000000000000')
    with app.app_context():
        row = HoaDon(makh=app.config['TEST_CUSTOMER_ID'], manv=app.config['TEST_STAFF_ID'], tongtien=150000,
                     trangthai='Chưa thanh toán')
        db.session.add(row); db.session.commit()
        return row.mahd


def provider(data, calls=None):
    def get(url, **kwargs):
        if calls is not None:
            calls.append(kwargs)
        params = kwargs['params']
        rows = [row for row in data if params['transaction_date_min'] <= row['transaction_date'] <= params['transaction_date_max']]
        return Resp(sorted(rows, key=lambda row: row['id'], reverse=True)[:params['limit']])
    return get


def test_sync_pays_invoice_once_and_is_idempotent(app, invoice, monkeypatch):
    calls = []
    data = [tx(87190190, f'150183800144 HD{invoice} CHUYEN TIEN MOMO', 150000), tx(87173779, 'chuyen tien qua MoMo', 10000)]
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider(data, calls))
    with app.app_context():
        assert sepay_sync_service.sync() == 2
        assert sepay_sync_service.sync() == 0          # đã xử lý: không lặp
        assert db.session.get(HoaDon, invoice).trangthai == 'Đã thanh toán'
        assert ThanhToan.query.filter_by(mahd=invoice).count() == 1
        assert PaymentWebhookEvent.query.filter_by(provider='sepay').count() == 2
    assert calls[0]['headers']['Authorization'] == 'Bearer test-sepay-key'
    assert calls[0]['params']['account_number'] == '000000000000'


def test_webhook_and_sync_do_not_double_count(app, client, invoice, monkeypatch):
    item = tx(555, f'HD{invoice}', 150000)
    r = client.post('/api/payment/webhook/sepay', headers={'Authorization': 'Apikey test-sepay-key'},
                    json={'id': '555', 'content': f'HD{invoice}', 'transferAmount': 150000, 'transferType': 'in'})
    assert r.status_code == 200
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider([item]))
    with app.app_context():
        assert sepay_sync_service.sync() == 0
        assert ThanhToan.query.filter_by(mahd=invoice).count() == 1


def test_old_and_underpaid_transactions_are_not_applied(app, invoice, monkeypatch):
    data = [tx(1, f'HD{invoice}', 150000, minutes_ago=60 * 72), tx(2, f'HD{invoice}', 100000)]
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider(data))
    with app.app_context():
        sepay_sync_service.sync()
        assert db.session.get(HoaDon, invoice).trangthai == 'Chưa thanh toán'


def test_customer_invoice_get_is_read_only_worker_confirms_payment(app, client, customer_auth_headers, invoice, monkeypatch):
    def no_network(*args, **kwargs):
        pytest.fail('GET must never wait for the bank')
    monkeypatch.setattr(sepay_sync_service.requests, 'get', no_network)
    r = client.get(f'/api/payment/invoices/{invoice}', headers=customer_auth_headers)
    assert r.status_code == 200 and r.json['trangthai'] == 'Chưa thanh toán'
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider([tx(9, f'HD{invoice}', 150000)]))
    with app.app_context():
        assert sepay_sync_service.sync() == 1
    assert client.get(f'/api/payment/invoices/{invoice}', headers=customer_auth_headers).json['trangthai'] == 'Đã thanh toán'


def test_disabled_or_network_error_is_safe(app, invoice, monkeypatch):
    def boom(*a, **k):
        raise sepay_sync_service.requests.ConnectionError()
    monkeypatch.setattr(sepay_sync_service.requests, 'get', boom)
    with app.app_context():
        with pytest.raises(sepay_sync_service.SyncError, match='provider_network'):
            sepay_sync_service.sync()
        app.config['SEPAY_POLL_ENABLED'] = False
        assert sepay_sync_service.sync() == 0


def test_more_than_fifty_transactions_and_late_arrival(app, invoice, monkeypatch):
    data = [tx(index, 'unrelated transfer', 1) for index in range(1, 121)]
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider(data))
    with app.app_context():
        assert sepay_sync_service.sync() == 120
        assert PaymentWebhookEvent.query.count() == 120
    data.append(tx(121, f'HD{invoice}', 150000, minutes_ago=60))
    with app.app_context():
        for _ in range(3):
            sepay_sync_service.sync()
        assert ThanhToan.query.filter_by(mahd=invoice).count() == 1


def test_crash_after_money_commit_before_checkpoint_replays_once(app, invoice, monkeypatch):
    data = [tx(1, f'HD{invoice}', 150000)]
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider(data))
    original = sepay_sync_service._owned_update
    def crash(state, **values):
        if 'last_success_at' in values and PaymentWebhookEvent.query.count():
            db.session.rollback()
            raise RuntimeError('synthetic checkpoint crash')
        return original(state, **values)
    monkeypatch.setattr(sepay_sync_service, '_owned_update', crash)
    with app.app_context():
        with pytest.raises(sepay_sync_service.SyncError):
            sepay_sync_service.sync()
        assert ThanhToan.query.filter_by(mahd=invoice).count() == 1
        monkeypatch.setattr(sepay_sync_service, '_owned_update', original)
        sepay_sync_service.sync()
        assert ThanhToan.query.filter_by(mahd=invoice).count() == 1
        state = PaymentSyncState.query.one()
        assert state.last_success_at and state.lease_token is None


@pytest.mark.parametrize('result', [Resp([], 429), Resp(None), Resp({}), Resp('bad')])
def test_provider_failures_do_not_advance_checkpoint(app, invoice, monkeypatch, result):
    monkeypatch.setattr(sepay_sync_service.requests, 'get', lambda *a, **kw: result)
    with app.app_context():
        with pytest.raises(sepay_sync_service.SyncError):
            sepay_sync_service.sync()
        state = PaymentSyncState.query.one()
        assert state.window_start == state.overlap_start and state.last_success_at is None
        assert state.error_code and state.lease_token is None
        assert bool(state.lease_until) == (result.status_code == 429)


def test_window_requests_respect_provider_rate(app, invoice, monkeypatch, provider_clock):
    sent_at = []
    def fetch(*args, **kwargs):
        sent_at.append(provider_clock[0])
        return Resp([])
    monkeypatch.setattr(sepay_sync_service.requests, 'get', fetch)
    with app.app_context():
        sepay_sync_service.sync()
    assert len(sent_at) >= 4
    assert all(later - earlier >= 0.399 for earlier, later in zip(sent_at, sent_at[1:]))


def test_provider_retry_after_is_shared_and_preserves_checkpoint(app, invoice, monkeypatch):
    calls = []
    def limited(*args, **kwargs):
        calls.append(1)
        return Resp([], 429, {'x-sepay-userapi-retry-after': '120'})
    monkeypatch.setattr(sepay_sync_service.requests, 'get', limited)
    with app.app_context():
        with pytest.raises(sepay_sync_service.SyncError, match='provider_http_429'):
            sepay_sync_service.sync()
        state = PaymentSyncState.query.one()
        checkpoint = state.window_start
        assert state.lease_token is None and state.lease_until > ps.local_now() + timedelta(seconds=110)
        assert sepay_sync_service.claim_sync(ps.local_now(), checkpoint) is None
        with pytest.raises(sepay_sync_service.SyncError, match='provider_http_429'):
            sepay_sync_service.sync()
        assert len(calls) == 1 and state.window_start == checkpoint
        state.lease_until = ps.local_now() - timedelta(seconds=1)
        db.session.commit()
        monkeypatch.setattr(sepay_sync_service.requests, 'get', provider([]))
        sepay_sync_service.sync()
        db.session.expire_all()
        state = PaymentSyncState.query.one()
        assert state.last_success_at and state.error_code is None and state.lease_until is None


def test_backlog_older_than_initial_horizon_is_not_lost(app, invoice, monkeypatch):
    now = ps.local_now().replace(microsecond=0)
    data = [tx(1, f'HD{invoice}', 150000, minutes_ago=60 * 72)]
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider(data))
    with app.app_context():
        db.session.add(PaymentSyncState(name=sepay_sync_service.state_name(), window_start=now-timedelta(hours=73), overlap_start=now-timedelta(hours=48)))
        db.session.commit()
        sepay_sync_service.sync(now=now)
        assert ThanhToan.query.filter_by(mahd=invoice).count() == 1


def test_dense_windows_are_split_without_advancing_over_missing_rows(app, invoice, monkeypatch):
    monkeypatch.setattr(sepay_sync_service, 'PAGE_LIMIT', 4)
    app.config['SEPAY_SYNC_MAX_REQUESTS'] = 20
    now = ps.local_now().replace(microsecond=0)
    data = [tx(index, 'unrelated transfer', 1) for index in range(1, 7)]
    for index, row in enumerate(data):
        row['transaction_date'] = (now-timedelta(seconds=6-index)).strftime('%Y-%m-%d %H:%M:%S')
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider(data))
    with app.app_context():
        db.session.add(PaymentSyncState(name=sepay_sync_service.state_name(), window_start=now-timedelta(seconds=6), overlap_start=now-timedelta(seconds=6)))
        db.session.commit()
        sepay_sync_service.sync(now=now)
        assert PaymentWebhookEvent.query.count() == 6


def test_saturated_second_requires_reconciliation(app, invoice, monkeypatch):
    monkeypatch.setattr(sepay_sync_service, 'PAGE_LIMIT', 2)
    now = ps.local_now().replace(microsecond=0)
    start = now-timedelta(seconds=1)
    data = [dict(tx(index, '', 1), transaction_date=start.strftime('%Y-%m-%d %H:%M:%S')) for index in (1, 2)]
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider(data))
    with app.app_context():
        db.session.add(PaymentSyncState(name=sepay_sync_service.state_name(), window_start=start, overlap_start=start))
        db.session.commit()
        with pytest.raises(sepay_sync_service.SyncError, match='saturated_second'):
            sepay_sync_service.sync(now=now)
        assert PaymentSyncState.query.one().window_start == start


def test_real_page_limit_does_not_drop_more_than_five_thousand_rows(app, invoice, monkeypatch):
    now = ps.local_now().replace(microsecond=0)
    data = [dict(tx(index, '', 1), transaction_date=(now-timedelta(seconds=index)).strftime('%Y-%m-%d %H:%M:%S')) for index in range(1, 5202)]
    seen = set()
    calls = []
    monkeypatch.setattr(sepay_sync_service.requests, 'get', provider(data, calls))
    def process(rows, start, end, state):
        assert len(rows) < 5000
        fresh = {str(row['id']) for row in rows} - seen
        seen.update(fresh)
        return len(fresh)
    # Event idempotency is covered by real-pipeline tests above. This test
    # exercises the provider's actual 5000-row boundary without 5201 commits.
    monkeypatch.setattr(sepay_sync_service, '_process_window', process)
    with app.app_context():
        for _ in range(4):
            sepay_sync_service.sync(now=now)
        assert seen == {str(index) for index in range(1, 5202)}
        assert PaymentSyncState.query.one().window_start == now
    assert all(call['params']['limit'] == 5000 for call in calls)
