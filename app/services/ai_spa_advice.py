"""Read-only facts for customer advice. Prices use the existing pricing engine.

No customer names, wallet balances, treatment records or payment credentials are
included. The actor is supplied by the server (including the background worker).
"""
import unicodedata
from decimal import Decimal, InvalidOperation

from flask import current_app
from sqlalchemy import or_
from sqlalchemy.orm import joinedload, load_only, selectinload

from ..models import DichVu, GoiDichVu, GoiDichVuItem, LoyaltyReward
from ..time_utils import vn_iso
from . import service_pricing as pricing, loyalty_service as loyalty, loyalty_tier_service as tiers
from .spa_information import public_locations
from .vietqr_service import vietqr_available


def _fold(value):
    text = unicodedata.normalize('NFD', str(value or '').casefold().replace('đ', 'd'))
    return ''.join(c for c in text if unicodedata.category(c) != 'Mn')


def _options(search='', max_price_vnd=None, limit=20, offset=0):
    if not isinstance(search, str) or len(search) > 120:
        raise ValueError('Invalid search')
    if type(limit) is not int or not 1 <= limit <= 50 or type(offset) is not int or offset < 0:
        raise ValueError('Invalid pagination')
    budget = None
    if max_price_vnd is not None:
        try:
            if isinstance(max_price_vnd, bool):
                raise ValueError()
            budget = Decimal(str(max_price_vnd))
            if not budget.is_finite() or budget < 0:
                raise ValueError()
        except (ValueError, InvalidOperation):
            raise ValueError('Invalid budget')
    return _fold(search.strip()), budget, limit, offset


def _context(actor):
    return pricing.context(actor.get('makh') if actor and actor.get('kind') == 'customer' else None)


def _vnd(value):
    return int(round(Decimal(str(value))))


def _service(service, context):
    quote = pricing.quote(service, context)
    category = service.category if service.category and service.category.active else None
    return dict(madv=service.madv, tendv=service.tendv, gia_vnd=_vnd(quote['unit_price']),
                gia_goc_vnd=_vnd(quote['regular_price']), discount_percent=quote['discount_percent'],
                discount_ends_at=quote['discount_ends_at'], discount_scope=quote['discount_scope'],
                discount_tier_name=quote['tier_name'], quoted_at=quote['quoted_at'],
                thoiluong_phut=service.thoiluong or 60, mota=(service.mota or '')[:1000],
                loi_khuyen_suc_khoe=(service.health_advice or '')[:1000] or None,
                category_name=category.name if category else None,
                detail_url=f'/services/{service.madv}', booking_url=f'/appointments/create?service={service.madv}')


def service_catalog(actor=None, search='', max_price_vnd=None, only_discounted=False, limit=20, offset=0, **_):
    search, budget, limit, offset = _options(search, max_price_vnd, limit, offset)
    if type(only_discounted) is not bool:
        raise ValueError('Invalid discount filter')
    context = _context(actor)
    query = DichVu.query.filter(DichVu.active.isnot(False)).options(
        load_only(DichVu.madv, DichVu.tendv, DichVu.gia, DichVu.discount_rules, DichVu.thoiluong, DichVu.mota, DichVu.health_advice,
                  DichVu.category_id),
        joinedload(DichVu.category)).order_by(DichVu.tendv, DichVu.madv)
    rows = [_service(service, context) for service in query.all()]
    rows = [row for row in rows if (not search or search in _fold(' '.join([row['tendv'], row['mota'], row['category_name'] or ''])))
            and (budget is None or row['gia_vnd'] <= budget)
            and (not only_discounted or Decimal(row['discount_percent']) > 0)]
    return dict(services=rows[offset:offset+limit], total=len(rows), offset=offset,
                has_more=offset+limit < len(rows), as_of=vn_iso(context['at']),
                price_scope='customer_eligible' if context['customer_id'] else 'public',
                note='Giá hiện tại đã áp dụng ưu đãi dịch vụ phù hợp. Không cộng dồn các mức giảm; voucher/điểm được kiểm tra khi thanh toán.')


def current_promotions(actor=None, **kwargs):
    kwargs.pop('only_discounted', None)
    return service_catalog(actor=actor, only_discounted=True, **kwargs)


def package_catalog(actor=None, search='', max_price_vnd=None, limit=20, offset=0, **_):
    search, budget, limit, offset = _options(search, max_price_vnd, limit, offset)
    context = _context(actor)
    packages = GoiDichVu.query.filter_by(active=True, customer_sale_enabled=True).options(
        load_only(GoiDichVu.magoi, GoiDichVu.tengoi, GoiDichVu.mota, GoiDichVu.giagoi, GoiDichVu.validity_months),
        selectinload(GoiDichVu.items).joinedload(GoiDichVuItem.service).load_only(
            DichVu.madv, DichVu.tendv, DichVu.gia, DichVu.discount_rules, DichVu.active, DichVu.thoiluong)
    ).order_by(GoiDichVu.magoi).all()
    rows = []
    for package in packages:
        if search and search not in _fold(' '.join([package.tengoi, package.mota or '', *[item.service.tendv for item in package.items]])):
            continue
        if budget is not None and package.giagoi > budget:
            continue
        retail = sum(item.regular_unit_price_snapshot * item.total_sessions for item in package.items)
        single = sum(Decimal(pricing.quote(item.service, context)['unit_price']) * item.total_sessions for item in package.items)
        rows.append(dict(magoi=package.magoi, tengoi=package.tengoi, mota=(package.mota or '')[:1000],
            giagoi_vnd=_vnd(package.giagoi), validity_months=package.validity_months,
            total_sessions=sum(item.total_sessions for item in package.items),
            regular_total_vnd=_vnd(retail), savings_reference_vnd=_vnd(retail-package.giagoi),
            current_single_services_total_vnd=_vnd(single), difference_vs_current_single_vnd=_vnd(single-package.giagoi),
            items=[dict(madv=item.madv, tendv=item.service.tendv, total_sessions=item.total_sessions,
                        thoiluong_phut=item.service.thoiluong or 60, service_active=item.service.active is not False) for item in package.items],
            detail_url=f'/packages/{package.magoi}'))
    return dict(packages=rows[offset:offset+limit], total=len(rows), offset=offset, has_more=offset+limit<len(rows),
                as_of=vn_iso(context['at']), online_payment_available=vietqr_available(),
                usage_policy='Gói dùng được tại mọi cơ sở Bin Spa. Mua online không cần chọn cơ sở. Khách chọn cơ sở khi đặt từng buổi và dùng chung số buổi còn lại.',
                note='So sánh cùng số buổi: regular_total là giá lẻ tham chiếu của gói; current_single_services_total là giá dịch vụ lẻ hiện tại đã xét ưu đãi. Chưa trừ voucher/điểm. Mua gói khác với đặt một lịch dịch vụ lẻ; khách mở trang gói để xem điều kiện và tự xác nhận thanh toán.')


def loyalty_information(actor=None, search='', limit=20, offset=0, **_):
    search, _, limit, offset = _options(search, None, limit, offset)
    config = loyalty.serialize_config()
    authenticated_customer = bool(_context(actor)['customer_id'])
    rewards = []
    if authenticated_customer:
        query = loyalty.exclude_welcome_reward(LoyaltyReward.query.filter_by(active=True, allow_points_redemption=True))
        query = query.filter(or_(LoyaltyReward.stock.is_(None), LoyaltyReward.stock > 0)).order_by(LoyaltyReward.id)
        rewards = [loyalty.serialize_reward(reward) for reward in query.all()
                   if not search or search in _fold(reward.name + ' ' + (reward.description or ''))]
    return dict(rules=config, tiers=tiers.tiers(), rewards=rewards[offset:offset+limit], total_rewards=len(rewards),
                has_more=offset+limit<len(rewards), requires_login_for_rewards=not authenticated_customer,
                detail_url='/profile#loyalty',
                note='Điểm xét hạng khác điểm đang có để đổi thưởng. Cần đăng nhập để xem số dư, voucher cá nhân và điều kiện áp dụng; chatbot không tự đổi quà hay sử dụng điểm.')


def spa_information(actor=None, **_):
    return dict(name='Bin Spa', locations=public_locations(),
        links=dict(services='/services', packages='/packages', booking='/appointments/create',
                   appointments='/profile#appointments', loyalty='/profile#loyalty', contact='/#contact',
                   terms='/terms', privacy='/privacy', skin_analysis='/skin-analysis' if current_app.config.get('SKIN_ANALYSIS_ENABLED') else None),
        policies=dict(booking='Khách kiểm tra bản nháp và tự bấm Xác nhận đặt lịch. Giờ mở cửa công khai không bảo đảm còn chỗ; phải kiểm tra khung giờ trống.',
                      cancel='Khách chỉ tự hủy lịch chờ xác nhận/đã xác nhận trước giờ hẹn trong Hồ sơ. Các trường hợp khác liên hệ spa.',
                      package_payment='Mua gói trực tuyến qua VietQR khi khả dụng; khách muốn trả tiền mặt liên hệ quầy.',
                      no_show_grace_minutes=current_app.config.get('NO_SHOW_GRACE_MINUTES',30)),
        vietqr_available=vietqr_available(),
        note='Địa chỉ, hotline và giờ mở cửa cùng nguồn với trang chủ. Chưa có thông tin chính sách nào khác thì hướng dẫn liên hệ spa, không tự bịa.')
