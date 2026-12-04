"""Customer-selected branches remain authoritative when a future booking moves."""
from datetime import datetime, timedelta
import pytest
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models import LichHen, HoaDon, DichVu, ChiTietLichHen, ThanhToan, KhachHang, NhanVien, CaLam
from app.operations_models import BranchMembership
from app.time_utils import vn_now
from test_business_branches import sites


@pytest.fixture()
def moving_booking(app, sites):
    with app.app_context():
        service=DichVu(tendv='Dịch vụ chuyển cơ sở',gia=100000,thoiluong=60,active=True)
        db.session.add(service);db.session.flush()
        appointment=db.session.get(LichHen,sites['appointments'][0])
        appointment.trangthai='confirmed'
        appointment.ngaygio=datetime.fromisoformat(sites['day']+'T12:00')
        appointment.ghichu='Khách cần tư vấn trước buổi chăm sóc'
        db.session.add(ChiTietLichHen(malh=appointment.malh,madv=service.madv,price_snapshot={'unit_price':'100000','regular_price':'100000'}))
        db.session.commit()
        return dict(sites,appointment=appointment.malh,service=service.madv,invoice=sites['invoices'][0])


@pytest.mark.parametrize('paid',[False,True])
def test_customer_moves_booking_and_only_new_branch_sees_it(app,client,customer_auth_headers,staff_auth_headers,admin_auth_headers,moving_booking,paid):
    s=moving_booking; url=f"/api/appointments/{s['appointment']}/branch"
    with app.app_context():
        invoice=db.session.get(HoaDon,s['invoice'])
        if not paid:
            invoice.trangthai='Chưa thanh toán'
            ThanhToan.query.filter_by(mahd=invoice.mahd).delete()
        db.session.commit()
    response=client.put(url,headers=customer_auth_headers,json={'branch_id':s['b']})
    assert response.status_code==200,response.json
    assert response.json['appointment']['branch_id']==s['b']
    assert response.json['appointment']['manv']==s['staff_b']
    with app.app_context():
        appointment=db.session.get(LichHen,s['appointment']);invoice=db.session.get(HoaDon,s['invoice'])
        assert (appointment.branch_id,appointment.manv)==(s['b'],s['staff_b'])
        assert appointment.ngaygio==datetime.fromisoformat(s['day']+'T12:00')
        assert [d.madv for d in appointment.chitiet]==[s['service']]
        assert appointment.chitiet[0].price_snapshot['unit_price']=='100000'
        assert invoice.branch_id==(s['a'] if paid else s['b'])
        assert invoice.tongtien==100000
        note=appointment.ghichu
        assert 'Đổi cơ sở' in note and 'Khách cần tư vấn' in note
    assert client.get(f"/api/admin/appointments/{s['appointment']}",headers=s['ma']).status_code==403
    assert client.get(f"/api/admin/appointments/{s['appointment']}",headers=s['mb']).status_code==200
    assert client.get(f"/api/me/appointments?id={s['appointment']}",headers=staff_auth_headers).json['total']==0
    own=client.get(f"/api/me/appointments?id={s['appointment']}",headers=s['sb'])
    assert own.status_code==200,own.json
    assert own.json['total']==1 and own.json['items'][0]['branch_id']==s['b']
    assert client.put(url,headers=customer_auth_headers,json={'branch_id':s['b']}).status_code==200
    with app.app_context():
        assert db.session.get(LichHen,s['appointment']).ghichu==note
    mine=client.get('/api/appointments/my-appointments',headers=customer_auth_headers).json
    saved=next(row for row in mine['appointments'] if row['malh']==s['appointment'])
    assert saved['branch_id']==s['b'] and saved['branch_name']=='Cơ sở B'
    assert saved['can_change_branch'] is True and 'google.com/maps' in saved['branch_map_url']


def test_unavailable_target_rolls_back_everything(app,client,customer_auth_headers,moving_booking):
    s=moving_booking
    with app.app_context():
        db.session.get(CaLam,s['shifts'][1]).gioketthuc=datetime.strptime('10:00','%H:%M').time()
        db.session.commit()
    response=client.put(f"/api/appointments/{s['appointment']}/branch",headers=customer_auth_headers,json={'branch_id':s['b']})
    assert response.status_code==409,response.json
    with app.app_context():
        appointment=db.session.get(LichHen,s['appointment'])
        assert (appointment.branch_id,appointment.manv)==(s['a'],s['staff_a'])
        assert 'Đổi cơ sở' not in appointment.ghichu
        assert db.session.get(HoaDon,s['invoice']).branch_id==s['a']


def test_customer_cannot_move_another_customers_booking_or_use_staff_token(app,client,staff_auth_headers,moving_booking):
    s=moving_booking;url=f"/api/appointments/{s['appointment']}/branch"
    assert client.put(url,json={'branch_id':s['b']}).status_code==401
    assert client.put(url,headers=staff_auth_headers,json={'branch_id':s['b']}).status_code==403
    with app.app_context():
        other=KhachHang(hoten='Khách khác',taikhoan='branch_move_other',matkhau='fixture',trangthai='active')
        db.session.add(other);db.session.commit()
        headers={'Authorization':'Bearer '+create_access_token(identity=f'customer:{other.makh}')}
    assert client.put(url,headers=headers,json={'branch_id':s['b']}).status_code==403


@pytest.mark.parametrize('state,past',[('completed',False),('cancelled',False),('in_progress',False),('confirmed',True)])
def test_only_future_unstarted_bookings_can_move(app,client,customer_auth_headers,moving_booking,state,past):
    s=moving_booking
    with app.app_context():
        appointment=db.session.get(LichHen,s['appointment']);appointment.trangthai=state
        if past:appointment.ngaygio=vn_now()-timedelta(minutes=1)
        db.session.commit()
    response=client.put(f"/api/appointments/{s['appointment']}/branch",headers=customer_auth_headers,json={'branch_id':s['b']})
    assert response.status_code==400,response.json
    mine=client.get('/api/appointments/my-appointments',headers=customer_auth_headers).json
    assert not next(row for row in mine['appointments'] if row['malh']==s['appointment'])['can_change_branch']


@pytest.mark.parametrize('branch',[None,True,0,'unassigned',999999,'10.3'])
def test_invalid_branch_does_not_mutate_booking(app,client,customer_auth_headers,moving_booking,branch):
    s=moving_booking
    response=client.put(f"/api/appointments/{s['appointment']}/branch",headers=customer_auth_headers,json={'branch_id':branch})
    assert response.status_code==400,response.json
    with app.app_context():
        assert db.session.get(LichHen,s['appointment']).branch_id==s['a']


def test_technician_shared_between_branches_does_not_conflict_with_current_booking(app,client,customer_auth_headers,moving_booking):
    s=moving_booking
    with app.app_context():
        db.session.add(BranchMembership(branch_id=s['b'],staff_id=s['staff_a']))
        staff_a=db.session.get(NhanVien,s['staff_a']);staff_b=db.session.get(NhanVien,s['staff_b'])
        staff_a.calam.append(db.session.get(CaLam,s['shifts'][1]));staff_b.trangthai=False
        db.session.commit()
    response=client.put(f"/api/appointments/{s['appointment']}/branch",headers=customer_auth_headers,json={'branch_id':s['b']})
    assert response.status_code==200,response.json
    assert response.json['appointment']['manv']==s['staff_a']


def test_multiple_branches_require_customer_selection_at_creation(client,customer_auth_headers,moving_booking):
    s=moving_booking
    payload={'madv_list':[s['service']],'ngaygio':s['day']+'T14:00','manv':s['staff_b']}
    assert client.post('/api/appointments/create',headers=customer_auth_headers,json=payload).status_code==400
    payload['branch_id']=s['a']
    assert client.post('/api/appointments/create',headers=customer_auth_headers,json=payload).status_code==409
    payload['branch_id']=s['b']
    created=client.post('/api/appointments/create',headers=customer_auth_headers,json=payload)
    assert created.status_code==201,created.json
    assert created.json['appointment']['branch_id']==s['b']
    assert created.json['appointment']['manv']==s['staff_b']
