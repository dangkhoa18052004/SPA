"""Customer advice uses live business facts; provider calls are mocked."""
from datetime import timedelta
from decimal import Decimal
import json

import pytest

from app.extensions import db
from app.models import (DichVu, GoiDichVuPurchase, AIBookingDraft, LichHen, LoyaltyWallet,
                        LoyaltyPointTransaction, LoyaltyReward, ChiTietLichHen)
from app.services import ai_service, ai_spa_advice as advice, service_pricing as pricing, package_service as packages
from app.services.spa_information import public_locations
from test_ai_booking_agent import ai_app, FakeGemini, call, text, chat, tool_results


@pytest.fixture
def catalog(ai_app, app, monkeypatch):
    now = pricing.vn_now()
    monkeypatch.setattr(pricing, 'vn_now', lambda: now)
    rule = lambda percent, selected=None, start=-1, end=1: dict(percent=str(percent),
        starts_at=(now+timedelta(days=start)).isoformat(),
        ends_at=(now+timedelta(days=end)).isoformat() if end is not None else None, tier_codes=selected)
    with app.app_context():
        massage = db.session.get(DichVu, ai_app['massage'])
        massage.discount_rules = pricing.validate_rules([rule(10),rule(20,['member'],end=None),rule(50,['gold']),rule(70,start=-3,end=-1),rule(80,start=2,end=3)])
        massage.anhdichvu = b'private-image-not-for-ai'
        pack = packages.save_package(dict(tengoi='Massage thư giãn 5 buổi',giagoi=1300000,validity_months=6,
            mota='Chăm sóc theo buổi, khách chủ động sắp lịch.',items=[dict(madv=massage.madv,total_sessions=5)]))
        hidden = packages.save_package(dict(tengoi='Gói chỉ bán tại quầy',giagoi=900000,validity_months=3,
            customer_sale_enabled=False,items=[dict(madv=massage.madv,total_sessions=4)]))
        stopped = packages.save_package(dict(tengoi='Gói đã ngừng',giagoi=900000,active=False,
            items=[dict(madv=massage.madv,total_sessions=4)]))
        reward = LoyaltyReward(name='Voucher đổi điểm',description='Giảm khi đủ điểm',reward_type='voucher_amount',
            reward_value=50000,points_cost=50,validity_days=30,active=True,allow_points_redemption=True,allow_manual_gift=False,stock=10,apply_to='both')
        empty = LoyaltyReward(name='Quà hết hàng',reward_type='voucher_amount',reward_value=50000,points_cost=50,
            active=True,allow_points_redemption=True,stock=0,apply_to='both')
        db.session.add_all([reward,empty]);db.session.commit()
        return dict(ai_app,package=pack.magoi,hidden=hidden.magoi,stopped_package=stopped.magoi,reward=reward.id,now=now)


def customer(app):
    return {'kind':'customer','makh':app.config['TEST_CUSTOMER_ID']}


@pytest.mark.parametrize('reference', ['__booking_url_2__', '_booking_url_2_', r'\_\_booking\_url\_2\_\_', '[Đặt lịch](__booking_url_999__)'])
def test_booking_placeholders_never_reach_customer_or_next_model_turn(ai_app, client, customer_auth_headers, monkeypatch, reference):
    fake = FakeGemini(text('**Chăm sóc da mặt**: ' + reference))
    monkeypatch.setattr(ai_service, 'call_gemini', fake)
    response = chat(client, customer_auth_headers, 'Tư vấn chăm sóc da',
                    history=[{'role':'model','text':reference}])
    assert response.status_code == 200
    assert response.json['reply'] == '**Chăm sóc da mặt**: [Đặt lịch](/appointments/create)'
    assert fake.payloads[0]['contents'][0]['parts'][0]['text'] == '[Đặt lịch](/appointments/create)'


def test_real_booking_link_is_preserved():
    reply = '[Đặt lịch](/appointments/create?service=12)'
    assert ai_service.normalize_booking_links(reply) == reply


def test_service_promotions_match_viewer_eligibility_and_time(catalog, app):
    with app.app_context():
        public = advice.current_promotions(actor={'kind':'anonymous'})['services']
        own = advice.current_promotions(actor=customer(app))['services']
        assert [(s['madv'],s['gia_vnd'],s['discount_percent']) for s in public] == [(catalog['massage'],270000,'10')]
        assert [(s['madv'],s['gia_vnd'],s['discount_percent']) for s in own] == [(catalog['massage'],240000,'20')]
        assert public[0]['discount_scope']=='public' and public[0]['discount_tier_name'] is None
        assert own[0]['discount_tier_name']=='Thành viên' and own[0]['discount_ends_at'] is None
        assert public[0]['gia_goc_vnd']==300000
        # Model-supplied customer/tier fields cannot impersonate a member.
        forged=ai_service.run_tool('get_current_promotions_tool',{'makh':app.config['TEST_CUSTOMER_ID'],'tier':{'code':'gold'}},{'kind':'anonymous'})
        assert forged['services'][0]['gia_vnd']==270000


def test_search_budget_pagination_and_no_images_or_internal_fields(catalog, app):
    with app.app_context():
        result=advice.service_catalog(actor=customer(app),search='massage thu gian',max_price_vnd=250000,limit=1)
        assert result['total']==1 and result['services'][0]['gia_vnd']==240000
        assert advice.service_catalog(actor={'kind':'anonymous'},max_price_vnd=250000)['total']==0
        assert advice.service_catalog(actor={'kind':'anonymous'},search='đã ngừng')['total']==0
        first=advice.service_catalog(limit=1);second=advice.service_catalog(limit=1,offset=1)
        assert first['has_more'] and first['services'][0]['madv']!=second['services'][0]['madv']
        sent=json.dumps(result,ensure_ascii=False)
        for field in ['private-image-not-for-ai','anhdichvu','commission','Nguyễn Thị Lan','0912345678']:
            assert field not in sent


@pytest.mark.parametrize('args',[{'max_price_vnd':'NaN'},{'max_price_vnd':True},{'max_price_vnd':-1},{'limit':0},{'limit':10000},{'offset':-1},{'only_discounted':'yes'}])
def test_invalid_tool_filters_are_controlled(catalog, app,args):
    with app.app_context():
        result=ai_service.run_tool('get_available_services_tool',args,{'kind':'anonymous'})
        assert result['ok'] is False


def test_package_terms_use_current_prices_and_exclude_hidden_sales(catalog,app):
    with app.app_context():
        result=advice.package_catalog(actor=customer(app),search='massage',max_price_vnd=1500000)
        assert result['total']==1
        pack=result['packages'][0]
        assert pack['magoi']==catalog['package'] and pack['total_sessions']==5 and pack['validity_months']==6
        assert pack['giagoi_vnd']==1300000 and pack['regular_total_vnd']==1500000
        assert pack['savings_reference_vnd']==200000
        assert pack['current_single_services_total_vnd']==1200000 and pack['difference_vs_current_single_vnd']==-100000
        assert pack['detail_url']==f"/packages/{catalog['package']}"
        assert pack['items'][0]['total_sessions']==5
        assert advice.package_catalog(max_price_vnd=1000000)['packages']==[]


def test_loyalty_facts_read_only_and_reward_catalog_requires_customer(catalog,app):
    with app.app_context():
        public=advice.loyalty_information(actor={'kind':'anonymous'})
        own=advice.loyalty_information(actor=customer(app))
        assert public['rewards']==[] and public['requires_login_for_rewards'] is True
        assert [r['id'] for r in own['rewards']]==[catalog['reward']]
        assert own['rules']['earn_points']==10 and own['tiers'][0]['code']=='member'
        assert not any(field in own for field in ['makh','name','available_points','wallet','my_rewards'])
        for model in [AIBookingDraft,LichHen,GoiDichVuPurchase,LoyaltyWallet,LoyaltyPointTransaction]:
            assert model.query.count()==0
        assert not db.session.new and not db.session.dirty


def test_spa_contact_matches_home_and_flags_unavailable_payments(catalog,app,client):
    with app.app_context():
        app.config.update(VIETQR_BANK_ID='',VIETQR_ACCOUNT_NO='',VIETQR_ACCOUNT_NAME='')
        info=advice.spa_information()
        assert info['locations']==public_locations() and info['vietqr_available'] is False
        assert info['links']['booking']=='/appointments/create'
    home=client.get('/').get_data(as_text=True)
    for location in info['locations']:
        assert location['address'] in home and location['phone_display'] in home and location['hours'] in home


def test_chat_can_read_all_advice_tools_without_buying_or_booking(catalog,app,client,customer_auth_headers,monkeypatch):
    fake=FakeGemini(call('get_current_promotions_tool'),call('get_packages_tool'),call('get_loyalty_information_tool'),
        call('get_spa_information_tool'),text('Bạn có thể so sánh dịch vụ giảm giá và [gói 5 buổi](/packages/1).'))
    monkeypatch.setattr(ai_service,'call_gemini',fake)
    response=chat(client,customer_auth_headers,'Tư vấn ưu đãi, gói liệu trình, điểm thành viên và địa chỉ spa')
    assert response.status_code==200 and response.json['draft'] is None
    assert response.json['tools_used']==['get_current_promotions_tool','get_packages_tool','get_loyalty_information_tool','get_spa_information_tool']
    prompt=fake.payloads[0]['system_instruction']['parts'][0]['text']
    assert 'không trừ discount_percent thêm lần nữa' in prompt and 'current_single_services_total_vnd' in prompt
    assert 'không dùng create_booking_draft_tool để mua' in prompt
    with app.app_context():
        assert AIBookingDraft.query.count()==0 and LichHen.query.count()==0 and GoiDichVuPurchase.query.count()==0


def test_discounted_ai_draft_and_confirmed_snapshot_agree(catalog,app,client,customer_auth_headers,monkeypatch):
    fake=FakeGemini(call('create_booking_draft_tool',madv_list=[catalog['massage']],ngaygio=catalog['slot']),text('Hãy kiểm tra bản nháp.'))
    monkeypatch.setattr(ai_service,'call_gemini',fake)
    draft=chat(client,customer_auth_headers,'Đặt massage thư giãn').json['draft']
    assert draft['tong_tien_vnd']==240000 and draft['dich_vu'][0]['gia_vnd']==240000
    response=client.post('/api/ai/booking/confirm',headers=customer_auth_headers,json={'draft_id':draft['draft_id'],'health':{'conditions':['none']}})
    assert response.status_code==201 and response.json['draft']['tong_tien_vnd']==240000
    with app.app_context():
        booked=ChiTietLichHen.query.one();assert Decimal(booked.price_snapshot['unit_price'])==240000
        service=db.session.get(DichVu,catalog['massage']);service.gia=400000;service.discount_rules=[];db.session.commit()
    repeated=client.post('/api/ai/booking/confirm',headers=customer_auth_headers,json={'draft_id':draft['draft_id'],'health':{'conditions':['none']}})
    assert repeated.status_code==200 and repeated.json['draft']['tong_tien_vnd']==240000


def test_advice_worker_keeps_customer_discount_context(catalog,app,client,customer_auth_headers,monkeypatch):
    from uuid import uuid4
    from app.services import ai_chat_jobs as jobs
    app.config['AI_CHAT_JOBS_ENABLED']=True
    fake=FakeGemini(call('get_current_promotions_tool'),text('Ưu đãi dành cho bạn.'))
    monkeypatch.setattr(ai_service,'call_gemini',fake)
    request_id=str(uuid4())
    response=client.post('/api/ai/chat/jobs',headers=customer_auth_headers,json={'request_id':request_id,'message':'Ưu đãi nào phù hợp với tôi?','history':[]})
    assert response.status_code==202
    with app.app_context(): assert jobs.process_next()==request_id
    response=client.get('/api/ai/chat/jobs/'+request_id,headers=customer_auth_headers)
    assert response.json['status']=='SUCCEEDED'
    result=tool_results(fake.payloads[1])[0]['response']['result']
    assert result['services'][0]['gia_vnd']==240000
    assert result['price_scope']=='customer_eligible'
