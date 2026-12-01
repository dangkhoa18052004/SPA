"""SePay v1 bounded time windows, durable progress and cross-worker leases.

Contract: https://developer.sepay.vn/vi/sepay-api/v1/api-giao-dich
Full windows are bisected; a saturated single second requires reconciliation.
"""
import hashlib
import secrets
import threading
import time
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

import requests
from flask import current_app
from sqlalchemy import or_, select, update

from ..extensions import db
from ..models import PaymentWebhookEvent, PaymentSyncState
from ..time_utils import vn_now

SEPAY_LIST_URL = 'https://my.sepay.vn/userapi/transactions/list'
PAGE_LIMIT = 5000
LEASE_SECONDS = 120
_request_lock = threading.Lock()
_last_request_at = None


class SyncError(RuntimeError):
    """Safe operational code without provider payloads or credentials."""


class ProviderRateLimit(SyncError):
    def __init__(self, retry_after):
        super().__init__('provider_http_429')
        self.retry_after = retry_after


def _pace_requests():
    # SePay v1 permits three calls/second. Space requests, including window
    # subdivisions and overlap replay, instead of exhausting a batch in a burst.
    global _last_request_at
    with _request_lock:
        if _last_request_at is not None:
            delay = 0.4 - (time.monotonic() - _last_request_at)
            if delay > 0:
                time.sleep(delay)
        _last_request_at = time.monotonic()


def _token():
    return (current_app.config.get('SEPAY_API_TOKEN') or current_app.config.get('SEPAY_API_KEY') or '').strip()


def enabled():
    return bool(current_app.config.get('SEPAY_POLL_ENABLED', True)) and bool(_token())


def state_name():
    account = str(current_app.config.get('VIETQR_ACCOUNT_NO') or '').strip()
    return 'sepay:' + hashlib.sha256(account.encode()).hexdigest()


def fetch_recent(limit=PAGE_LIMIT, *, start, end):
    params = dict(limit=limit, transaction_date_min=start.strftime('%Y-%m-%d %H:%M:%S'),
                  transaction_date_max=(end - timedelta(seconds=1)).strftime('%Y-%m-%d %H:%M:%S'))
    account = str(current_app.config.get('VIETQR_ACCOUNT_NO') or '').strip()
    if not account:
        raise SyncError('missing_account')
    params['account_number'] = account
    try:
        _pace_requests()
        response = requests.get(SEPAY_LIST_URL, headers={'Authorization': f'Bearer {_token()}'}, params=params,
            timeout=min(30, max(1, int(current_app.config.get('SEPAY_TIMEOUT', 15)))))
        if response.status_code == 429:
            headers = getattr(response, 'headers', {})
            try:
                retry_after = max(1, min(86400, int(headers.get('x-sepay-userapi-retry-after', headers.get('Retry-After', '1')))))
            except (ValueError, TypeError, OverflowError):
                retry_after = 1
            raise ProviderRateLimit(retry_after)
        if response.status_code != 200:
            raise SyncError('provider_http_' + str(response.status_code))
        body = response.json()
    except requests.RequestException:
        raise SyncError('provider_network') from None
    except ValueError:
        raise SyncError('provider_json') from None
    if not isinstance(body, dict) or body.get('status') != 200 or body.get('error') or not isinstance(body.get('transactions'), list):
        raise SyncError('provider_contract')
    if not all(isinstance(tx, dict) for tx in body['transactions']):
        raise SyncError('provider_transaction')
    return body['transactions']


def to_webhook_payload(tx):
    try:
        amount = Decimal(str(tx.get('amount_in') or '0'))
    except InvalidOperation:
        raise SyncError('invalid_amount') from None
    if not amount.is_finite() or amount < 0:
        raise SyncError('invalid_amount')
    return dict(id=tx.get('id'), gateway=tx.get('bank_brand_name'), transactionDate=tx.get('transaction_date'),
        accountNumber=tx.get('account_number'), content=tx.get('transaction_content') or '',
        transferType='in' if amount > 0 else 'out', transferAmount=str(amount),
        referenceCode=tx.get('reference_number'), source='sepay-userapi')


def claim_sync(now, initial_start):
    from .runtime_service import insert_for
    table = PaymentSyncState.__table__
    name, owner = state_name(), secrets.token_hex(24)
    with db.engine.begin() as conn:
        conn.execute(insert_for(table).values(name=name, window_start=initial_start, overlap_start=initial_start)
            .on_conflict_do_nothing(index_elements=['name']))
        changed = conn.execute(update(table).where(table.c.name == name, or_(table.c.lease_until.is_(None),
            table.c.lease_until <= now)).values(lease_token=owner, lease_until=now + timedelta(seconds=LEASE_SECONDS)))
        if changed.rowcount != 1:
            return None
        row = conn.execute(select(table).where(table.c.name == name)).mappings().one()
    return dict(row)


def _owned_update(state, **values):
    table = PaymentSyncState.__table__
    with db.engine.begin() as conn:
        changed = conn.execute(update(table).where(table.c.name == state['name'],
            table.c.lease_token == state['lease_token'], table.c.lease_until > vn_now()).values(**values))
    if changed.rowcount != 1:
        raise SyncError('lease_lost')


def _process_window(transactions, start, end, state):
    from .vietqr_service import process_sepay_transaction
    account = str(current_app.config.get('VIETQR_ACCOUNT_NO') or '').strip()
    parsed = []
    for tx in transactions:
        try:
            when = datetime.strptime(str(tx.get('transaction_date')), '%Y-%m-%d %H:%M:%S')
        except ValueError:
            raise SyncError('invalid_timestamp') from None
        if not start <= when < end:
            raise SyncError('provider_window_mismatch')
        if str(tx.get('account_number') or '').strip() != account:
            raise SyncError('provider_account_mismatch')
        if not str(tx.get('id') or '').strip():
            raise SyncError('missing_transaction_id')
        parsed.append((when, str(tx['id']), tx))
    ids = [key for _, key, _ in parsed]
    seen = set(db.session.execute(select(PaymentWebhookEvent.external_transaction_id).where(
        PaymentWebhookEvent.provider == 'sepay', PaymentWebhookEvent.external_transaction_id.in_(ids),
        PaymentWebhookEvent.status.in_(('processed', 'ignored', 'rejected')))).scalars()) if ids else set()
    db.session.rollback()
    processed = 0
    for _, key, tx in sorted(parsed, key=lambda item: (item[0], item[1])):
        if key in seen:
            continue
        _owned_update(state, lease_until=vn_now() + timedelta(seconds=LEASE_SECONDS))
        process_sepay_transaction(to_webhook_payload(tx))
        event = db.session.execute(select(PaymentWebhookEvent).filter_by(provider='sepay', external_transaction_id=key)).scalar_one_or_none()
        if not event or event.status not in ('processed', 'ignored', 'rejected'):
            db.session.rollback()
            raise SyncError('event_not_durable')
        db.session.rollback()
        seen.add(key)
        processed += 1
    return processed


def sync(max_age_hours=48, now=None):
    """Resume backlog and overlap. Only complete windows advance checkpoints.

    Worker/operator only; no network calls from GET. Requests are budgeted so
    other capabilities still run. Payment events make crash replay idempotent.
    """
    if not enabled():
        return 0
    if not str(current_app.config.get('VIETQR_ACCOUNT_NO') or '').strip():
        raise SyncError('missing_account')
    now = (now or vn_now()).replace(microsecond=0)
    initial = now - timedelta(hours=max_age_hours)
    state = claim_sync(vn_now(), initial)
    if state is None:
        table = PaymentSyncState.__table__
        with db.engine.connect() as connection:
            cooling_down = connection.execute(select(table.c.name).where(table.c.name == state_name(),
                table.c.lease_token.is_(None), table.c.lease_until > vn_now(),
                table.c.error_code == 'provider_http_429')).first()
        if cooling_down:
            raise SyncError('provider_http_429')
        return 0
    processed = 0
    cooldown_until = None
    budget = max(2, min(20, int(current_app.config.get('SEPAY_SYNC_MAX_REQUESTS', 8))))
    try:
        turn = 0
        while budget > 0:
            column = 'window_start' if turn % 2 == 0 else 'overlap_start'
            turn += 1
            start = state[column]
            if column == 'overlap_start' and start >= now:
                start = initial
                state[column] = start
            if start >= now:
                budget -= 1
                continue
            step = timedelta(seconds=1) if state.get('error_code') == 'window_subdivide_retry' else timedelta(hours=6)
            end = min(now, start + step)
            while True:
                _owned_update(state, lease_until=vn_now() + timedelta(seconds=LEASE_SECONDS))
                rows = fetch_recent(start=start, end=end)
                budget -= 1
                if len(rows) < PAGE_LIMIT:
                    break
                seconds = int((end - start).total_seconds())
                if seconds <= 1:
                    raise SyncError('saturated_second_reconciliation_required')
                if budget <= 0:
                    _owned_update(state, error_code='window_subdivide_retry')
                    return processed
                end = start + timedelta(seconds=max(1, seconds // 2))
            processed += _process_window(rows, start, end, state)
            peer = 'overlap_start' if column == 'window_start' else 'window_start'
            values = {column: end}
            if state[peer] == start:
                values[peer] = end
            state[column] = end
            state.update(values)
            _owned_update(state, **values, last_success_at=vn_now(), error_code=None)
        return processed
    except Exception as error:
        db.session.rollback()
        if isinstance(error, ProviderRateLimit):
            cooldown_until = vn_now() + timedelta(seconds=error.retry_after)
        code = str(error) if isinstance(error, SyncError) else 'processing_failed'
        try:
            _owned_update(state, error_code=code)
        except SyncError:
            pass
        current_app.logger.error('[sepay-sync] %s', code)
        raise SyncError(code) from None
    finally:
        table = PaymentSyncState.__table__
        with db.engine.begin() as conn:
            conn.execute(update(table).where(table.c.name == state['name'], table.c.lease_token == state['lease_token'])
                .values(lease_token=None, lease_until=cooldown_until))
