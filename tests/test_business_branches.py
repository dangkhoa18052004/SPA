from datetime import datetime, time, timedelta
import pytest
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models import NhanVien, LichHen, HoaDon, ThanhToan, CaLam, DichVu, DanhMucDichVu
from app.operations_models import Branch, BranchMembership
from app.services import package_service as packages
from app.time_utils import vn_now


@pytest.fixture()
def sites(app):
    app.config.update(ATTENDANCE_ENABLED=True, ATTENDANCE_SIMPLE_MODE=False, BI_REPORTS_ENABLED=True)
    with app.app_context():
        a, b = Branch(name='Cơ sở A'), Branch(name='Cơ sở B')
        db.session.add_all([a,b]); db.session.flush()
        staff_a = db.session.get(NhanVien, app.config['TEST_STAFF_ID'])
        manager_a = db.session.get(NhanVien, app.config['TEST_STAFF2_ID']); manager_a.role='manager'
        staff_b = NhanVien(hoten='Nhân viên B',taikhoan='branch_staff_b',matkhau='fixture',macv=staff_a.macv,role='staff')
        manager_b = NhanVien(hoten='Quản lý B',taikhoan='branch_manager_b',matkhau='fixture',macv=staff_a.macv,role='manager')
        db.session.add_all([staff_b,manager_b]); db.session.flush()
        for site,staff,manager in [(a,staff_a,manager_a),(b,staff_b,manager_b)]:
            db.session.add_all([BranchMembership(branch_id=site.id,staff_id=staff.manv),BranchMembership(branch_id=site.id,staff_id=manager.manv,can_manage=True)])
        day=(vn_now()+timedelta(days=2)).date()
        shifts=[]; appointments=[]; invoices=[]
        for site,staff,amount in [(a,staff_a,100000),(b,staff_b,200000),(None,staff_a,300000)]:
            shift=CaLam(branch_id=site.id if site else None,ngay=day,giobatdau=time(9),gioketthuc=time(18),sogio=9)
            db.session.add(shift); db.session.flush(); staff.calam.append(shift)
            appt=LichHen(branch_id=site.id if site else None,makh=app.config['TEST_CUSTOMER_ID'],manv=staff.manv,ngaygio=datetime.combine(day,time(10)),trangthai='completed')
            db.session.add(appt); db.session.flush()
            invoice=HoaDon(branch_id=site.id if site else None,malh=appt.malh,makh=appt.makh,manv=staff.manv,tongtien=amount,payable_amount=amount,trangthai='Đã thanh toán')
            db.session.add(invoice); db.session.flush()
            db.session.add(ThanhToan(mahd=invoice.mahd,sotien=amount,phuongthuc='Tiền mặt',ngaythanhtoan=datetime.combine(day,time(11))))
            shifts.append(shift.maca);appointments.append(appt.malh);invoices.append(invoice.mahd)
        db.session.commit()
        token=lambda staff:{'Authorization':'Bearer '+create_access_token(identity=f'staff:{staff.manv}')}
        return dict(a=a.id,b=b.id,staff_a=staff_a.manv,staff_b=staff_b.manv,ma=token(manager_a),mb=token(manager_b),sb=token(staff_b),shifts=shifts,appointments=appointments,invoices=invoices,day=day.isoformat())


def test_staff_branch_labels_filters_and_manager_scope(client,admin_auth_headers,sites):
    s=sites
    rows=client.get('/api/admin/staff/list-all?branch_id='+str(s['a']),headers=admin_auth_headers)
    assert rows.status_code==200,rows.json
    assert s['staff_a'] in [r['manv'] for r in rows.json]
    assert s['staff_b'] not in [r['manv'] for r in rows.json]
    assert all(any(b['id']==s['a'] for b in r['branches']) for r in rows.json)
    assert s['staff_b'] not in [r['manv'] for r in client.get('/api/admin/staff/list-all',headers=s['ma']).json]
    assert client.get('/api/admin/staff/list-all?branch_id='+str(s['b']),headers=s['ma']).status_code==403


def test_shift_creation_listing_and_registration_are_separate(client,staff_auth_headers,sites):
    s=sites
    for headers,own,foreign in [(s['ma'],s['a'],s['b']),(s['mb'],s['b'],s['a'])]:
        payload=dict(branch_id=foreign,ngay=s['day'],giobatdau='08:00',gioketthuc='09:00')
        assert client.post('/api/admin/shifts',headers=headers,json=payload).status_code==403
        payload['branch_id']=own
        assert client.post('/api/admin/shifts',headers=headers,json=payload).status_code==201
        rows=client.get('/api/admin/shifts',headers=headers).json
        assert all(r['branch_id']==own for r in rows)
    assert client.post('/api/admin/shifts/register',headers=staff_auth_headers,json={'maca':s['shifts'][1]}).status_code==403
    assert client.post('/api/admin/shifts/register',headers=s['sb'],json={'maca':s['shifts'][0]}).status_code==403
    assert client.post('/api/admin/shifts/register',headers=staff_auth_headers,json={'maca':s['shifts'][0]}).status_code==201


def test_appointment_and_invoice_lists_details_filter_legacy_separately(client,admin_auth_headers,sites):
    s=sites
    for branch,expected in [(str(s['a']),s['appointments'][0]),(str(s['b']),s['appointments'][1]),('unassigned',s['appointments'][2])]:
        response=client.get('/api/admin/appointments?branch_id='+branch,headers=admin_auth_headers)
        assert response.status_code==200,response.json
        assert [r['malh'] for r in response.json]==[expected]
        assert 'branch_name' in response.json[0]
        stats=client.get('/api/admin/appointments/statistics?branch_id='+branch,headers=admin_auth_headers)
        assert stats.status_code==200,stats.json
        assert stats.json['statistics']['total']==1
    for headers,index in [(s['ma'],0),(s['mb'],1)]:
        rows=client.get('/api/admin/appointments',headers=headers).json
        assert [r['malh'] for r in rows]==[s['appointments'][index]]
        other=1-index
        assert client.get(f"/api/admin/appointments/{s['appointments'][other]}",headers=headers).status_code==403
        assert client.post(f"/api/admin/appointments/{s['appointments'][other]}/complete",headers=headers).status_code==403
        assert client.get(f"/api/admin/billing/transactions/service/{s['invoices'][other]}",headers=headers).status_code==403
        assert client.get(f"/api/admin/invoices/{s['invoices'][other]}/loyalty",headers=headers).status_code==403
        billing=client.get('/api/admin/billing/transactions',headers=headers).json
        assert billing['stats']['total']==1
        assert [r['branch_id'] for r in billing['transactions']]==[s['a'] if index==0 else s['b']]


def test_finance_summary_series_and_bi_use_same_scope(client,admin_auth_headers,sites):
    s=sites
    for branch,total,count in [(str(s['a']),100000,1),(str(s['b']),200000,1),('unassigned',300000,1),('',600000,3)]:
        query=f"from={s['day']}&to={s['day']}&branch_id={branch}"
        summary=client.get('/api/analytics/summary?'+query,headers=admin_auth_headers)
        assert summary.status_code==200,summary.json
        assert summary.json['revenue']['total']==total
        assert summary.json['appointments']['total']==count
        series=client.get('/api/analytics/revenue-timeseries?'+query,headers=admin_auth_headers).json
        assert series['total_revenue']==total
        bi=client.get('/api/admin/bi/report?'+query,headers=admin_auth_headers)
        assert bi.status_code==200,bi.json
        assert float(bi.json['business']['revenue']['total'])==total
        assert bi.json['business']['appointments']['total']==count
    assert client.get('/api/analytics/summary?branch_id='+str(s['b']),headers=s['ma']).status_code==403
    manager=client.get(f"/api/analytics/summary?from={s['day']}&to={s['day']}",headers=s['ma']).json
    assert manager['revenue']['total']==100000


def test_new_booking_and_package_sale_require_real_branch(app,client,admin_auth_headers,sites):
    s=sites
    with app.app_context():
        category=DanhMucDichVu(name='Theo cơ sở',slug='branch-test')
        db.session.add(category);db.session.flush()
        service=DichVu(tendv='Dịch vụ theo cơ sở',gia=100000,thoiluong=60,category_id=category.id,active=True)
        db.session.add(service);db.session.flush();service_id=service.madv
        package=packages.save_package(dict(tengoi='Gói theo cơ sở',giagoi=100000,items=[dict(madv=service_id,total_sessions=1)]))
        package_id=package.magoi
        db.session.commit()
    payload=dict(makh=app.config['TEST_CUSTOMER_ID'],magoi=package_id,payment_method='cash')
    assert client.post('/api/admin/package-sales',headers=admin_auth_headers,json=payload).status_code==400
    payload['branch_id']=s['b']
    denied=client.post('/api/admin/package-sales',headers=s['ma'],json=payload)
    assert denied.status_code==403,denied.json
    sale=client.post('/api/admin/package-sales',headers=admin_auth_headers,json=payload)
    assert sale.status_code==201,sale.json
    assert sale.json['purchase']['branch_id']==s['b']
    assert client.get('/api/admin/package-sales/'+str(sale.json['purchase']['id']),headers=s['ma']).status_code==403
    booking=dict(makh=app.config['TEST_CUSTOMER_ID'],madv_list=[service_id],ngaygio=s['day']+'T12:00',manv=s['staff_b'],branch_id=s['a'])
    denied=client.post('/api/admin/appointments',headers=admin_auth_headers,json=booking)
    assert denied.status_code==409,denied.json
    booking['branch_id']=s['b']
    created=client.post('/api/admin/appointments',headers=admin_auth_headers,json=booking)
    assert created.status_code==201,created.json
    assert created.json['appointment']['branch_id']==s['b']
    with app.app_context():
        appointment=db.session.get(LichHen,created.json['malh']);appointment.trangthai='completed';db.session.commit()
    invoice=client.post(f"/api/admin/appointments/{created.json['malh']}/create-invoice",headers=admin_auth_headers)
    assert invoice.status_code==201,invoice.json
    with app.app_context():
        assert db.session.get(HoaDon,invoice.json['invoice_id']).branch_id==s['b']


@pytest.mark.parametrize('channel', ['online', 'counter'])
def test_combo_balance_is_shared_across_branches(app, client, sites, customer_auth_headers,
                                                admin_auth_headers, monkeypatch, channel):
    from app.services import appointment_service, billing_service
    monkeypatch.setattr(appointment_service, 'send_appointment_confirmation_email_async', lambda *a, **k: None)
    app.config.update(VIETQR_BANK_ID='TESTBANK', VIETQR_ACCOUNT_NO='123456', VIETQR_ACCOUNT_NAME='TEST SPA')
    with app.app_context():
        service = DichVu(tendv='Massage toàn thân', gia=250000, thoiluong=60, active=True)
        db.session.add(service)
        db.session.flush()
        package = packages.save_package(dict(tengoi='Combo hai buổi', giagoi=400000,
                                             items=[dict(madv=service.madv, total_sessions=2)]))
        package_id, service_id = package.magoi, service.madv
        db.session.commit()

    if channel == 'online':
        for url in ['/packages', f'/packages/{package_id}']:
            page = client.get(url).get_data(as_text=True)
            assert 'packageBranch' not in page and 'tại mọi cơ sở' in page
        url = f'/api/packages/{package_id}/purchase'
        result = client.post(url, headers=customer_auth_headers, json={'payment_method': 'vietqr'})
        assert result.status_code == 201, result.json
        assert result.json['purchase']['branch_id'] is None
        assert result.json['purchase']['branch_name'] == 'Trực tuyến toàn hệ thống'
        # Old customer clients cannot assign online sales to a physical branch.
        legacy = client.post(url, headers=customer_auth_headers, json={'branch_id': sites['a'], 'sale_channel': 'staff'})
        assert legacy.status_code == 201 and legacy.json['purchase']['branch_id'] is None
    else:
        result = client.post('/api/admin/package-sales', headers=admin_auth_headers, json={
            'makh': app.config['TEST_CUSTOMER_ID'], 'magoi': package_id, 'payment_method': 'cash',
            'branch_id': sites['a']})
        assert result.status_code == 201 and result.json['purchase']['branch_id'] == sites['a']

    with app.app_context():
        purchase, card, _ = packages.confirm_purchase(result.json['purchase']['id'], 400000)
        assert billing_service.serialize_package(purchase)['branch_name'] == result.json['purchase']['branch_name']
        paid_day = purchase.paid_at.date().isoformat()
        card_id = card.mathe
        db.session.commit()

    def reserve(branch, hour):
        return client.post('/api/appointments/create', headers=customer_auth_headers, json={
            'madv_list': [service_id], 'ngaygio': f"{sites['day']}T{hour}:00", 'branch_id': branch,
            'package_usages': [dict(mathe=card_id, madv=service_id, quantity=1)]})

    for branch, hour in [(sites['b'], 12), (sites['a'], 15)]:
        booking = reserve(branch, hour)
        assert booking.status_code == 201, booking.json
        assert booking.json['appointment']['branch_id'] == branch
    card = client.get(f'/api/packages/my-treatments/{card_id}', headers=customer_auth_headers).json['treatment']
    assert card['items'][0]['reserved'] == 2 and card['items'][0]['available_sessions'] == 0
    assert reserve(sites['b'], 17).status_code == 400
    for branch, amount in [('', 400000), (sites['a'], 400000 if channel == 'counter' else 0), (sites['b'], 0)]:
        summary = client.get(f'/api/analytics/summary?from={paid_day}&to={paid_day}&branch_id={branch}',
                             headers=admin_auth_headers)
        assert summary.json['revenue']['total'] == amount
