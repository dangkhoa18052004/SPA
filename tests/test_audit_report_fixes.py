from decimal import Decimal
import pytest
from app.extensions import db
from app.models import DichVu, DanhMucDichVu
from app.services import package_service
from app.services.appointment_service import AppointmentValidationError
from app.services.spa_information import public_locations


def test_paid_package_gift_is_zero_and_not_part_of_paid_allocation(app):
    with app.app_context():
        service = DichVu(tendv='Lấy nhân mụn', gia=200000, thoiluong=45, active=True)
        gift = DichVu(tendv='Gội đầu', gia=200000, thoiluong=30, active=True)
        db.session.add_all([service, gift]); db.session.flush()
        payload = dict(tengoi='Gói nặn mụn', giagoi=1800000, validity_months=6,
            items=[dict(madv=service.madv,total_sessions=10),dict(madv=gift.madv,total_sessions=1,is_gift=True)])
        package = package_service.save_package(payload)
        data = package_service.serialize_package(package)
        assert Decimal(data['paid_savings']) == 200000
        assert Decimal(data['gift_regular_total']) == 200000
        assert Decimal(data['savings']) == 400000
        assert data['items'][1]['is_gift'] is True
        assert Decimal(data['items'][1]['package_unit_value']) == 0
        assert Decimal(data['items'][0]['package_unit_value']) * 10 == 1800000
        # Old clients omitting the new flag must preserve an existing free gift.
        del payload['items'][1]['is_gift']
        package_service.save_package(payload, package)
        assert package_service.serialize_package(package)['items'][1]['is_gift'] is True
        payload['items'][0]['is_gift'] = True
        with pytest.raises(AppointmentValidationError):
            package_service.save_package(payload, package)


def test_related_recommendations_keep_published_category(app, client):
    with app.app_context():
        group = DanhMucDichVu(name='Chăm sóc da',slug='cham-soc-da',active=True)
        db.session.add(group);db.session.flush()
        first = DichVu(tendv='Chăm sóc da A',gia=200000,thoiluong=45,active=True,category_id=group.id)
        second = DichVu(tendv='Chăm sóc da B',gia=250000,thoiluong=60,active=True,category_id=group.id)
        db.session.add_all([first,second]);db.session.commit(); service_id=first.madv; related_id=second.madv
    response=client.get(f'/api/recommendations/related/{service_id}')
    assert response.status_code==200
    related=next(item for item in response.json['items'] if item.get('madv')==related_id)
    assert related['category_name']=='Chăm sóc da'
    assert related['category_slug']=='cham-soc-da'


def test_legal_contact_uses_admin_location_and_confirmed_contact(app,client):
    from app.operations_models import Branch
    with app.app_context():
        db.session.add(Branch(name='Bin Spa',address='Xã Tân Vĩnh Lộc, TP.HCM',active=True));db.session.commit()
        location=public_locations()[0]
        assert location['phone']=='0387829152'
        assert location['hours']=='09:00–18:00'
        from app.services.ai_spa_advice import spa_information
        ai_location=spa_information()['locations'][0]
        assert ai_location['phone']==location['phone'] and ai_location['hours']==location['hours']
    for path in ('/privacy','/terms'):
        html=client.get(path).get_data(as_text=True)
        assert 'Xã Tân Vĩnh Lộc, TP.HCM' in html and '0387829152' in html and '09:00–18:00' in html
        assert '236 Lê Văn Sỹ' not in html and 'Nhơn Đức' not in html


def test_confirmed_map_point_is_the_same_point_as_attendance(app):
    from app.operations_models import Branch
    from app.models import NhanVien
    from app.services import attendance_service as att
    from urllib.parse import urlsplit,parse_qs
    with app.app_context():
        branch=Branch(name='Bin Spa',address='Xã Tân Vĩnh Lộc',active=True)
        db.session.add(branch);db.session.flush()
        actor=db.session.get(NhanVien,app.config['TEST_ADMIN_ID'])
        policy=att.save_policy(actor,branch.id,dict(att.DEFAULT_POLICY),'Xác nhận tọa độ chấm công và bản đồ')
        assert policy.settings['latitude']==10.787001153946369
        assert policy.settings['longitude']==106.57964577987936
        assert parse_qs(urlsplit(public_locations()[0]['map_url']).query)['query']==['10.78700115,106.57964578']
        updated=att.save_policy(actor,branch.id,dict(att.DEFAULT_POLICY,retention_days=60),'Cập nhật thời gian giữ dữ liệu')
        assert updated.settings['latitude']==policy.settings['latitude']
        assert updated.settings['longitude']==att.DEFAULT_POLICY['longitude']
        with pytest.raises(att.OperationsError):att.validate_policy(dict(latitude=91,longitude=106))


def test_communication_preferences_are_absent_when_both_flags_are_off(app,client):
    app.config.update(CRM_ENABLED=False,CUSTOMER_CONSENT_ENABLED=False)
    hidden=client.get('/profile').get_data(as_text=True)
    assert 'id="communicationPreferences"' not in hidden
    assert 'js/customers/communication-preferences.js' not in hidden
    app.config['CUSTOMER_CONSENT_ENABLED']=True
    shown=client.get('/profile').get_data(as_text=True)
    assert 'id="communicationPreferences"' in shown
    assert 'js/customers/communication-preferences.js' in shown
