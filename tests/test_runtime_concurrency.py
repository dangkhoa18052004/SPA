"""A shared database limit must apply across independent connections/process contexts."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from app.services.runtime_service import consume_limit
from test_attendance_concurrency import concurrent_operations  # noqa: F401


def test_last_auth_attempt_is_granted_once(concurrent_operations):
    app = concurrent_operations
    barrier = Barrier(2)
    def attempt():
        barrier.wait(timeout=10)
        with app.app_context():
            return consume_limit('auth.staff_login', 'same-peer', 1, 900, datetime(2026, 10, 15, 9))[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: attempt(), range(2))) == [False, True]


def test_payment_sync_lease_has_one_owner_and_expires(concurrent_operations):
    from datetime import timedelta
    from app.services.sepay_sync_service import claim_sync
    from app.time_utils import vn_now
    app = concurrent_operations
    barrier = Barrier(2)
    now = vn_now()
    def attempt():
        barrier.wait(timeout=10)
        with app.app_context():
            return claim_sync(now, now - timedelta(hours=48))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    winners = [result for result in results if result]
    assert len(winners) == 1
    with app.app_context():
        renewed = claim_sync(now + timedelta(seconds=121), now)
        assert renewed and renewed['lease_token'] != winners[0]['lease_token']
        assert renewed['window_start'] == winners[0]['window_start']


def test_reset_race_changes_password_once(concurrent_operations):
    from datetime import timedelta
    from app.extensions import db
    from app.models import KhachHang
    from app.time_utils import vn_now
    from werkzeug.security import check_password_hash, generate_password_hash
    app = concurrent_operations
    with app.app_context():
        user = KhachHang(hoten='Reset race', taikhoan='reset-race', email='reset-race@example.test',
            matkhau=generate_password_hash('old-password'), trangthai='active',
            resettoken='123456', resettokenexpire=vn_now() + timedelta(minutes=10))
        db.session.add(user)
        db.session.commit()
        user_id = user.makh
    barrier = Barrier(2)
    def attempt(index):
        barrier.wait(timeout=10)
        with app.test_client() as client:
            return client.post('/api/auth/reset-password', json=dict(identifier='reset-race@example.test',
                reset_code='123456', matkhau=f'new-password-{index}')).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, (1, 2)))
    assert sorted(results) == [200, 400]
    with app.app_context():
        user = db.session.get(KhachHang, user_id)
        assert user.auth_version == 2 and user.resettoken is None
        winner = results.index(200) + 1
        assert check_password_hash(user.matkhau, f'new-password-{winner}')


def test_auth_budget_is_shared_by_two_python_processes(concurrent_operations):
    import json
    import os
    import subprocess
    import sys
    from app.extensions import db
    app = concurrent_operations
    with app.app_context():
        config = dict(TESTING=True, APP_ENV='testing', RENDER=False,
            SQLALCHEMY_DATABASE_URI=db.engine.url.render_as_string(hide_password=False),
            SQLALCHEMY_ENGINE_OPTIONS=app.config['SQLALCHEMY_ENGINE_OPTIONS'],
            SECRET_KEY=app.config['SECRET_KEY'], JWT_SECRET_KEY=app.config['JWT_SECRET_KEY'],
            AUTH_RATE_LIMIT_ENABLED=False, SEPAY_POLL_ENABLED=False)
    code = '''import json,sys
from datetime import datetime
from app import create_app
from app.services.runtime_service import consume_limit
app=create_app(json.load(sys.stdin))
with app.app_context(): print(int(consume_limit('process-test','same-account',1,900,datetime(2026,12,1,9))[0]))
'''
    def attempt(_):
        result = subprocess.run([sys.executable, '-c', code], input=json.dumps(config), capture_output=True,
            text=True, encoding='utf-8', env=dict(os.environ, PYTHON_DOTENV_DISABLED='1'), timeout=45)
        assert result.returncode == 0, 'Isolated worker process failed'
        return int(result.stdout.strip())
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, (1, 2))) == [0, 1]


def test_billing_unicode_search_and_cross_field_phrase(concurrent_operations):
    from app.extensions import db
    from app.models import KhachHang, NhanVien, HoaDon
    from app.services.billing_service import transactions
    app = concurrent_operations
    with app.app_context():
        customer = KhachHang(hoten='ĐỖ STRAẞE', taikhoan='unicode-billing', sdt='0901111222', matkhau='synthetic-hash', trangthai='active')
        db.session.add(customer)
        db.session.flush()
        invoice = HoaDon(makh=customer.makh, manv=NhanVien.query.filter_by(role='admin').one().manv,
            tongtien=100000, trangthai='Chưa thanh toán')
        db.session.add(invoice)
        db.session.commit()
        for search in ('đỗ strasse', 'strasse 0901111222', 'ĐỖ', 'Straße'):
            rows, stats = transactions(dict(search=search))
            assert stats['total'] == 1 and rows[0]['customer_name'] == 'ĐỖ STRAẞE'
        assert transactions(dict(search='strasse_'))[1]['total'] == 0  # LIKE metacharacters stay literal.
