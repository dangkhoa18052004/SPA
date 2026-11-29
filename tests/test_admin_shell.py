"""Shared admin shell rollout: React pages behind the flag, legacy pages kept as a fallback."""
import json
import pytest


def _build(tmp_path):
    folder = tmp_path / 'portal'
    (folder / '.vite').mkdir(parents=True)
    (folder / 'portal.js').write_text('')
    (folder / 'admin.css').write_text('')
    (folder / '.vite/manifest.json').write_text(json.dumps({'src/main.tsx': {'file': 'portal.js', 'css': ['admin.css']}}))


@pytest.mark.parametrize('missing', ['admin.css', 'lazy.js', 'missing-import'])
def test_admin_partial_build_returns_503_before_loading_broken_assets(app, client, tmp_path, monkeypatch, missing):
    _build(tmp_path)
    folder = tmp_path / 'portal'
    (folder / 'lazy.js').write_text('')
    manifest = {'src/main.tsx': {'file': 'portal.js', 'css': ['admin.css'], 'dynamicImports': ['lazy']},
                'lazy': {'file': 'lazy.js'}}
    if missing == 'missing-import':
        del manifest['lazy']
    else:
        (folder / missing).unlink()
    (folder / '.vite/manifest.json').write_text(json.dumps(manifest))
    monkeypatch.setattr(app, 'static_folder', str(tmp_path))
    app.config['BUSINESS_PORTAL_ENABLED'] = True
    from app.ui_assets import portal_assets
    with app.app_context():
        assert portal_assets('src/main.tsx') is None
    response = client.get('/admin/login')
    assert response.status_code == 503
    assert b'/static/portal/portal.js' not in response.data






def test_login_still_lands_on_profile(app, client):
    with app.app_context():
        from werkzeug.security import generate_password_hash
        from app.extensions import db
        from app.models import NhanVien
        staff = db.session.get(NhanVien, app.config['TEST_STAFF_ID'])
        staff.matkhau = generate_password_hash('secret-123')
        account = staff.taikhoan
        db.session.commit()
    result = client.post('/api/auth/login/staff', json={'taikhoan': account, 'matkhau': 'secret-123'})
    assert result.status_code == 200 and result.json['redirect_url'] == '/admin/profile'






def test_appointment_list_adds_customer_fields_and_filter(app, client, admin_auth_headers, staff_auth_headers):
    from datetime import datetime, time, timedelta
    from app.extensions import db
    from app.models import KhachHang, LichHen
    with app.app_context():
        other = KhachHang(hoten='Khách khác', sdt='0900000999', taikhoan='other_shell', matkhau='x', trangthai='active')
        db.session.add(other); db.session.flush()
        day = datetime.combine(datetime.now().date() + timedelta(days=1), time(10))
        db.session.add_all([LichHen(makh=app.config['TEST_CUSTOMER_ID'], ngaygio=day, trangthai='pending'),
                            LichHen(makh=other.makh, ngaygio=day, trangthai='pending')])
        db.session.commit()
        other_id = other.makh
        phone = db.session.get(KhachHang, app.config['TEST_CUSTOMER_ID']).sdt
    rows = client.get('/api/admin/appointments', headers=admin_auth_headers).json
    assert {r['makh'] for r in rows} >= {app.config['TEST_CUSTOMER_ID'], other_id}
    mine = client.get(f"/api/admin/appointments?makh={app.config['TEST_CUSTOMER_ID']}", headers=admin_auth_headers).json
    assert mine and all(r['makh'] == app.config['TEST_CUSTOMER_ID'] and r['khachhang_sdt'] == phone for r in mine)
    # Existing fields are unchanged for current callers, and staff still cannot read the desk list.
    assert {'malh', 'ngaygio', 'khachhang_hoten', 'dichvu_ten', 'nhanvien_hoten', 'trangthai', 'permissions'} <= set(mine[0])
    assert client.get('/api/admin/appointments', headers=staff_auth_headers).status_code == 403








def test_staff_list_and_personal_schedule_expose_ids(app, client, admin_auth_headers, staff_auth_headers):
    from datetime import date, time
    from app.extensions import db
    from app.models import CaLam, NhanVien, DangKyCaLam
    rows = client.get('/api/admin/staff/list-all', headers=admin_auth_headers).json
    assert rows and all('macv' in r and 'chucvu' in r for r in rows)
    with app.app_context():
        staff = db.session.get(NhanVien, app.config['TEST_STAFF_ID'])
        assigned = CaLam(ngay=date(2026, 10, 20), giobatdau=time(9), gioketthuc=time(12), sogio=3, hesoluong=1)
        open_shift = CaLam(ngay=date(2026, 10, 21), giobatdau=time(13), gioketthuc=time(17), sogio=4, hesoluong=1)
        db.session.add_all([assigned, open_shift]); db.session.flush()
        staff.calam.append(assigned)
        db.session.add(DangKyCaLam(manv=staff.manv, maca=open_shift.maca, trangthai='pending'))
        db.session.commit()
        ids = (assigned.maca, open_shift.maca)
    result = client.get('/api/admin/my-schedule-list?start_date=2026-10-19&end_date=2026-10-25', headers=staff_auth_headers).json['schedule']
    by_code = {r['trangthai_code']: r for r in result}
    assert by_code['approved']['maca'] == ids[0] and by_code['pending']['maca'] == ids[1] and by_code['pending']['reg_id']
    # Existing fields are unchanged.
    assert {'ngay', 'ten_ca', 'giobatdau', 'gioketthuc', 'trangthai_text', 'colleagues'} <= set(by_code['approved'])


ADMIN_PATHS = ['/admin/login', '/admin/dashboard', '/admin/profile', '/admin/appointments',
    '/admin/customers', '/admin/invoices', '/admin/package-sales', '/admin/services', '/admin/packages',
    '/admin/packages/new', '/admin/packages/3', '/admin/packages/3/edit', '/admin/staff', '/admin/roles',
    '/admin/shifts', '/admin/approve-shifts', '/admin/my-schedule', '/admin/register-shift',
    '/admin/loyalty', '/admin/reviews', '/admin/chat']


@pytest.mark.parametrize('path', ADMIN_PATHS)
def test_admin_renderer_is_stable_without_retired_flags(app, client, tmp_path, monkeypatch, path):
    monkeypatch.setattr(app, 'static_folder', str(tmp_path))
    app.config.update(PAYROLL_V2_ENABLED=True, BUSINESS_PORTAL_ENABLED=False,
        ADMIN_BOOKING_REACT_ENABLED=False, ADMIN_BILLING_REACT_ENABLED=False,
        ADMIN_CATALOG_REACT_ENABLED=False, ADMIN_PEOPLE_REACT_ENABLED=False, ADMIN_CARE_REACT_ENABLED=False)
    assert client.get(path).status_code == 503
    _build(tmp_path)
    for suffix in ['', '?ui=legacy', '?ui=react']:
        page = client.get(path + suffix)
        assert page.status_code == 200
        assert b'portal.js' in page.data and page.data.count(b'id="root"') == 1
    (tmp_path / 'portal/admin.css').unlink()
    assert client.get(path + '?ui=legacy').status_code == 503


def test_retired_skin_service_map_uses_not_found_page(app, client, tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'static_folder', str(tmp_path))
    _build(tmp_path)
    assert client.get('/admin/skin-service-map?ui=legacy').status_code == 404


def test_admin_capabilities_are_no_longer_rollout_flags(app, client, staff_auth_headers):
    app.config.update(BUSINESS_PORTAL_ENABLED=False, ADMIN_BOOKING_REACT_ENABLED=False,
        ADMIN_BILLING_REACT_ENABLED=False, ADMIN_CATALOG_REACT_ENABLED=False,
        ADMIN_PEOPLE_REACT_ENABLED=False, ADMIN_CARE_REACT_ENABLED=False)
    body = client.get('/api/me/operations', headers=staff_auth_headers).json
    assert all(body['features'][key] for key in ['business_portal','admin_booking','admin_billing',
        'admin_catalog','admin_people','admin_care'])
    assert body['user']['role'] == 'staff'


@pytest.mark.parametrize('payroll', [True, False])
@pytest.mark.parametrize('old, new', [
    ('/admin/salary', '/admin/operations/payroll'),
    ('/admin/my-salary', '/employee/income'),
])
def test_old_salary_links_only_open_current_portal(app, client, payroll, old, new):
    app.config.update(EMPLOYEE_PORTAL_ENABLED=True, PAYROLL_V2_ENABLED=payroll)
    response = client.get(old + '?ui=legacy')
    assert response.status_code == 302 and response.location == new
    app.config['EMPLOYEE_PORTAL_ENABLED'] = False
    assert client.get(old).status_code == 404
