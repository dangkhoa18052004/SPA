"""Promotion eligibility, privacy and frozen prices across both invoice flows."""
from datetime import timedelta
from decimal import Decimal
import json
import pytest
from app.extensions import db
from app.models import DichVu, HoaDon, LichHen, ChiTietLichHen, ChiTietHoaDon
from app.services import service_pricing as pricing, loyalty_service as loyalty
from test_phase4_packages_care import package_data  # noqa: F401


@pytest.fixture
def promotion(app, package_data, monkeypatch):
    clock = [pricing.vn_now()]
    monkeypatch.setattr(pricing, 'vn_now', lambda: clock[0])
    rules = [dict(percent='10', starts_at=clock[0].isoformat(),
                  ends_at=(clock[0] + timedelta(days=10)).isoformat(), tier_codes=None)]
    with app.app_context():
        service = db.session.get(DichVu, package_data['service'])
        service.gia = 200000
        service.discount_rules = pricing.validate_rules(rules)
        db.session.commit()
    return dict(package_data, clock=clock, rules=rules)


def book(client, headers, data, prepay=False, expected=None):
    payload = dict(madv_list=[data['service']], ngaygio=data['slot'].isoformat(),
                   payment_option='prepay' if prepay else 'at_spa')
    if expected is not None:
        payload['expected_prices'] = expected
    return client.post('/api/appointments/create', headers=headers, json=payload)


def test_public_discount_starts_inclusive_ends_exclusive(app, client, promotion):
    url = f"/api/services/{promotion['service']}"
    current = client.get(url)
    assert current.json['service']['gia'] == '180000.00'
    assert current.json['service']['regular_price'] == '200000.00'
    assert 'no-store' in current.headers['Cache-Control']
    promotion['clock'][0] -= timedelta(seconds=1)
    assert client.get(url).json['service']['gia'] == '200000.00'
    promotion['clock'][0] += timedelta(days=10, seconds=1)
    ended = client.get(url).json['service']
    assert ended['gia'] == '200000.00' and 'discount_percent' not in ended


@pytest.mark.parametrize('unlimited',[False,True])
def test_exact_tier_only_no_leak_and_no_client_tier_override(app, client, customer_auth_headers, promotion, unlimited):
    with app.app_context():
        service = db.session.get(DichVu, promotion['service'])
        rules = promotion['rules']; rules[0]['tier_codes'] = ['gold']
        if unlimited:
            rules[0]['ends_at'] = None
        service.discount_rules = pricing.validate_rules(rules)
        config = loyalty.get_config(); config.tier_count_adjustments = True; db.session.add(config)
        loyalty.admin_adjust_points(promotion['customer'], 500, 'Test tier', app.config['TEST_ADMIN_ID'], 'gold')
        db.session.commit()
    url = f"/api/services/{promotion['service']}"
    guest = client.get(url + '?tier=gold&makh=' + str(promotion['customer'])).json['service']
    assert guest['gia'] == '200000.00' and 'discount_percent' not in guest and 'discount_rules' not in guest
    gold = client.get(url, headers=customer_auth_headers).json['service']
    assert gold['gia'] == '180000.00' and gold['discount_label'] == 'Ưu đãi hạng Vàng'
    with app.app_context():
        loyalty.admin_adjust_points(promotion['customer'], 500, 'Test higher tier', app.config['TEST_ADMIN_ID'], 'diamond')
        db.session.commit()
    diamond = client.get(url, headers=customer_auth_headers).json['service']
    assert diamond['gia'] == '200000.00' and 'discount_percent' not in diamond


def test_catalog_filter_and_sort_use_effective_price(client, promotion):
    result = client.get('/api/services?max_price=190000&sort=price-asc&page=1').json
    assert [s['madv'] for s in result['services']] == [promotion['service']]
    assert result['services'][0]['gia'] == '180000.00'


def test_discount_catalog_filters_before_paging(app, client, promotion):
    from app.models import DanhMucDichVu
    with app.app_context():
        category = DanhMucDichVu(name='Ưu đãi', slug='uu-dai', active=True)
        db.session.add(category)
        db.session.flush()
        for i in range(12):
            db.session.add(DichVu(tendv=f'Ưu đãi {i:02d}', gia=100000, active=True, category_id=category.id,
                discount_rules=pricing.validate_rules([dict(promotion['rules'][0], percent=str(i+1))])))
        for name, rule in [('Hết hạn', dict(promotion['rules'][0], ends_at=promotion['clock'][0].isoformat(),
                                          starts_at=(promotion['clock'][0]-timedelta(days=1)).isoformat())),
                           ('Chưa bắt đầu', dict(promotion['rules'][0], starts_at=(promotion['clock'][0]+timedelta(days=1)).isoformat()))]:
            db.session.add(DichVu(tendv=name, gia=100000, active=True, category_id=category.id, discount_rules=pricing.validate_rules([rule])))
        db.session.add(DichVu(tendv='Đã ngừng hoạt động', gia=100000, active=False,
                            category_id=category.id, discount_rules=promotion['rules']))
        db.session.commit()
    url = '/api/services?sort=discount&category=uu-dai&search=Ưu%20đãi&page='
    first = client.get(url+'1').json
    second = client.get(url+'2').json
    assert first['total'] == second['total'] == 12 and first['total_pages'] == 2
    assert [Decimal(s['discount_percent']) for s in first['services']+second['services']] == list(map(Decimal, range(12,0,-1)))
    assert client.get('/api/services?sort=discount&category=uu-dai').json['total'] == 12
    assert client.get('/api/services?sort=discount&category=uu-dai&max_price=90000').json['total'] == 3
    assert client.get('/api/services?sort=discount&search=khong-khop&page=1').json['total'] == 0


def test_discount_catalog_respects_customer_eligibility(app, client, promotion, customer_auth_headers):
    with app.app_context():
        db.session.get(DichVu, promotion['service']).discount_rules = pricing.validate_rules([
            dict(promotion['rules'][0], tier_codes=['gold'])])
        config = loyalty.get_config(); config.tier_count_adjustments = True; db.session.add(config)
        loyalty.admin_adjust_points(promotion['customer'], 500, 'Test tier', app.config['TEST_ADMIN_ID'], 'gold')
        db.session.commit()
    assert client.get('/api/services?sort=discount&tier=gold').json['total'] == 0
    result = client.get('/api/services?sort=discount', headers=customer_auth_headers).json
    assert [s['madv'] for s in result['services']] == [promotion['service']]


@pytest.mark.parametrize('prepay', [False, True])
@pytest.mark.parametrize('unlimited',[False,True])
def test_booking_freezes_discount_across_expiry_and_price_edits(app, client, customer_auth_headers, admin_auth_headers, promotion, prepay, unlimited):
    if unlimited:
        with app.app_context():
            db.session.get(DichVu,promotion['service']).discount_rules = pricing.validate_rules([dict(promotion['rules'][0],ends_at=None)])
            db.session.commit()
    result = book(client, customer_auth_headers, promotion, prepay, {str(promotion['service']): '180000.00'})
    assert result.status_code == 201, result.json
    malh = result.json['appointment']['malh']
    with app.app_context():
        detail = db.session.get(ChiTietLichHen, (malh, promotion['service']))
        assert detail.price_snapshot['unit_price'] == '180000.00'
        service = db.session.get(DichVu, promotion['service']); service.gia = 400000; service.discount_rules = []
        appointment = db.session.get(LichHen, malh); appointment.trangthai = 'completed'
        db.session.commit()
    promotion['clock'][0] += timedelta(days=11)
    created = client.post(f'/api/admin/appointments/{malh}/create-invoice', headers=admin_auth_headers)
    assert created.status_code in ((409,) if prepay else (200, 201)), created.json
    with app.app_context():
        invoice = HoaDon.query.filter_by(malh=malh).one()
        assert invoice.tongtien == Decimal('180000')
        assert invoice.chitiet[0].dongia == Decimal('180000')
        assert invoice.chitiet[0].price_snapshot['regular_price'] == '200000.00'


def test_changed_price_confirmation_rejects_without_creating_booking(app, client, customer_auth_headers, promotion):
    response = book(client, customer_auth_headers, promotion, expected={str(promotion['service']): '1'})
    assert response.status_code == 409, response.json
    with app.app_context():
        assert LichHen.query.filter_by(makh=promotion['customer']).count() == 0


@pytest.mark.parametrize('patch', [dict(percent='NaN'), dict(percent=100), dict(percent=101), dict(tier_codes=[]),
                                  dict(tier_codes=['fake']), dict(ends_at='bad')])
def test_invalid_rules_are_rejected_atomically(app, client, admin_auth_headers, promotion, patch):
    rule = dict(promotion['rules'][0], **patch)
    response = client.put(f"/api/admin/services/{promotion['service']}", headers=admin_auth_headers,
                          data={'discount_rules': json.dumps([rule])})
    assert response.status_code == 400, response.json
    with app.app_context():
        assert db.session.get(DichVu, promotion['service']).discount_rules[0]['percent'] == '10'


def test_permissions_and_staff_quote(app, client, staff_auth_headers, customer_auth_headers, admin_auth_headers, promotion):
    url = f"/api/admin/services/{promotion['service']}"
    assert client.put(url, headers=staff_auth_headers, data={'discount_rules':'[]'}).status_code == 403
    assert client.get('/api/admin/service-prices?makh=' + str(promotion['customer']), headers=customer_auth_headers).status_code == 403
    response = client.get('/api/admin/service-prices?makh=' + str(promotion['customer']), headers=admin_auth_headers)
    assert response.status_code == 200
    assert next(s for s in response.json['services'] if s['madv']==promotion['service'])['gia'] == '180000.00'
    assert client.get('/api/admin/service-prices?makh=99999999999999999',headers=admin_auth_headers).status_code == 400
    assert client.get('/api/admin/service-prices?makh=' + str(promotion['customer']), headers=staff_auth_headers).status_code == 403


def test_voucher_and_points_apply_to_discounted_service_total(app, client, customer_auth_headers, promotion):
    result = book(client, customer_auth_headers, promotion, prepay=True)
    assert result.status_code == 201, result.json
    with app.app_context():
        invoice = HoaDon.query.filter_by(malh=result.json['appointment']['malh']).one()
        loyalty.admin_adjust_points(promotion['customer'], 1000, 'Test wallet', app.config['TEST_ADMIN_ID'], 'fund')
        reward = loyalty.save_reward(dict(name='Extra 10%', reward_type='voucher_percent', percentage_value=10, points_cost=50))
        voucher = loyalty.redeem_reward(promotion['customer'], reward.id, 'voucher')
        loyalty.apply_reward(invoice, voucher.id)
        assert invoice.reward_discount == Decimal('18000')
        loyalty.reserve_points(invoice, 10)
        assert loyalty.payable(invoice) == Decimal('152000')
        db.session.commit()


def test_best_offer_wins_and_membership_is_frozen_on_booking(app, client, customer_auth_headers, admin_auth_headers, promotion):
    with app.app_context():
        service = db.session.get(DichVu, promotion['service'])
        service.discount_rules = pricing.validate_rules(promotion['rules'] + [dict(promotion['rules'][0],percent=20,tier_codes=['gold'])])
        config = loyalty.get_config(); config.tier_count_adjustments = True; db.session.add(config)
        loyalty.admin_adjust_points(promotion['customer'], 500, 'Gold', app.config['TEST_ADMIN_ID'], 'gold')
        db.session.commit()
    response = book(client, customer_auth_headers, promotion)
    assert response.status_code == 201, response.json
    malh = response.json['appointment']['malh']
    with app.app_context():
        row = db.session.get(ChiTietLichHen, (malh, promotion['service']))
        assert row.price_snapshot['unit_price'] == '160000.00' and row.price_snapshot['tier_code'] == 'gold'
        loyalty.admin_adjust_points(promotion['customer'], 500, 'Diamond', app.config['TEST_ADMIN_ID'], 'diamond')
        db.session.get(LichHen, malh).trangthai = 'completed'
        db.session.commit()
    assert client.post(f'/api/admin/appointments/{malh}/create-invoice', headers=admin_auth_headers).status_code == 201
    with app.app_context():
        assert HoaDon.query.filter_by(malh=malh).one().tongtien == Decimal('160000')


def test_service_change_preserves_old_quotes_and_prices_only_new_items(app, client, customer_auth_headers, promotion):
    booked = book(client, customer_auth_headers, promotion)
    assert booked.status_code == 201
    malh = booked.json['appointment']['malh']
    with app.app_context():
        db.session.get(DichVu, promotion['service']).gia = 900000
        db.session.get(DichVu, promotion['other_service']).discount_rules = pricing.validate_rules([dict(promotion['rules'][0],percent=50)])
        db.session.commit()
    changed = client.put(f'/api/appointments/{malh}/services', headers=customer_auth_headers, json={
        'madv_list':[promotion['service'],promotion['other_service']],
        'expected_prices':{str(promotion['service']):'180000',str(promotion['other_service']):'150000'}})
    assert changed.status_code == 200, changed.json
    with app.app_context():
        assert db.session.get(ChiTietLichHen,(malh,promotion['service'])).price_snapshot['unit_price']=='180000.00'
        assert db.session.get(ChiTietLichHen,(malh,promotion['other_service'])).price_snapshot['unit_price']=='150000.00'


def test_optional_end_date_can_be_added_or_removed(app, client, admin_auth_headers, promotion):
    url=f"/api/admin/services/{promotion['service']}"
    detail=f"/api/services/{promotion['service']}"
    forever=dict(promotion['rules'][0],ends_at=None)
    assert client.put(url,headers=admin_auth_headers,data={'discount_rules':json.dumps([forever])}).status_code==200
    with app.app_context():
        assert db.session.get(DichVu,promotion['service']).discount_rules[0]['ends_at'] is None
    promotion['clock'][0]-=timedelta(seconds=1)
    assert client.get(detail).json['service']['gia']=='200000.00'
    promotion['clock'][0]+=timedelta(days=3650,seconds=1)
    active=client.get(detail).json['service']
    assert active['gia']=='180000.00' and active['discount_ends_at'] is None
    assert client.put(url,headers=admin_auth_headers,data={'discount_rules':json.dumps(promotion['rules'])}).status_code==200
    assert client.get(detail).json['service']['gia']=='200000.00'
    assert client.put(url,headers=admin_auth_headers,data={'discount_rules':json.dumps([forever])}).status_code==200
    assert client.get(detail).json['service']['gia']=='180000.00'


def test_omitted_end_is_normalized_but_empty_or_invalid_end_is_rejected(app,promotion):
    with app.app_context():
        rule=dict(promotion['rules'][0]);rule.pop('ends_at')
        assert pricing.validate_rules([rule])[0]['ends_at'] is None
        for end in ('',False,promotion['rules'][0]['starts_at']):
            with pytest.raises(ValueError):
                pricing.validate_rules([dict(rule,ends_at=end)])
