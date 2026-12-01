"""Service promotions and immutable booking quotes; callers own transactions."""
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_DOWN
import json
from flask import g, has_request_context, session, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from ..time_utils import vn_now, vn_naive, vn_iso


def _money(value):
    return Decimal(str(value)).quantize(Decimal('0.01'))


def validate_rules(raw):
    from .loyalty_tier_service import tiers
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            raise ValueError('Cấu hình giảm giá phải là JSON hợp lệ')
    if not isinstance(raw, list) or len(raw) > 20:
        raise ValueError('Mỗi dịch vụ có tối đa 20 chương trình giảm giá')
    codes = {t['code'] for t in tiers()} if raw else set()
    result = []
    for rule in raw:
        if not isinstance(rule, dict) or set(rule) - {'percent', 'starts_at', 'ends_at', 'tier_codes'}:
            raise ValueError('Chương trình giảm giá không hợp lệ')
        try:
            percent = Decimal(str(rule.get('percent')))
            if not percent.is_finite() or not 0 < percent < 100 or percent != percent.quantize(Decimal('0.01')):
                raise ValueError()
            start = vn_naive(datetime.fromisoformat(str(rule['starts_at'])))
            raw_end = rule.get('ends_at')
            end = vn_naive(datetime.fromisoformat(str(raw_end))) if raw_end is not None else None
            if end is not None and end <= start:
                raise ValueError()
        except (KeyError, ValueError, TypeError, InvalidOperation, OverflowError):
            raise ValueError('Mức giảm phải lớn hơn 0 và nhỏ hơn 100%; thời gian kết thúc phải sau bắt đầu')
        selected = rule.get('tier_codes')
        # NULL means public. An empty list must not silently become public.
        if selected is not None and (not isinstance(selected, list) or not selected
                or any(not isinstance(c, str) or c not in codes for c in selected)
                or len(set(selected)) != len(selected)):
            raise ValueError('Chọn ít nhất một hạng thành viên hợp lệ')
        result.append(dict(percent=str(percent), starts_at=vn_iso(start), ends_at=vn_iso(end) if end is not None else None,
                           tier_codes=selected))
    return result


def context(customer_id=None, *, allow_offline=False):
    if customer_id is None:
        return {'customer_id': None, 'tier': None, 'at': vn_now()}
    from ..extensions import db
    from ..models import KhachHang
    from .loyalty_tier_service import tier_status
    customer = db.session.get(KhachHang, customer_id)
    if not customer or customer.trangthai not in (('active', 'offline') if allow_offline else ('active',)):
        return {'customer_id': None, 'tier': None, 'at': vn_now()}
    return {'customer_id': customer_id, 'tier': tier_status(customer_id)['tier'], 'at': vn_now()}


def viewer_context():
    """Read authenticated identity only; never accept a tier/customer query argument."""
    if not has_request_context():
        return context()
    current_request = request._get_current_object()
    cached = g.get('service_price_context')
    if cached and cached[0] is current_request:
        return cached[1]
    verify_jwt_in_request(optional=True)
    identity = get_jwt_identity()
    customer_id = None
    if identity:
        if str(identity).startswith('customer:'):
            try:
                customer_id = int(identity.split(':', 1)[1])
            except (ValueError, IndexError):
                pass
    elif session.get('user_type') == 'customer':
        customer_id = session.get('user_id')
    result = context(customer_id)
    g.service_price_context = (current_request, result)
    return result


def quote(service, customer=None, at=None):
    customer = customer if customer is not None else viewer_context()
    at = at or customer.get('at') or vn_now()
    tier = customer.get('tier')
    valid = []
    for rule in service.discount_rules or []:
        start = vn_naive(datetime.fromisoformat(rule['starts_at']))
        end = vn_naive(datetime.fromisoformat(rule['ends_at'])) if rule.get('ends_at') is not None else None
        eligible = rule['tier_codes'] is None or tier and tier['code'] in rule['tier_codes']
        if eligible and start <= at and (end is None or at < end):
            valid.append(rule)
    rule = max(valid, key=lambda r: (Decimal(r['percent']), r['tier_codes'] is not None), default=None)
    regular = _money(service.gia)
    percent = Decimal(rule['percent']) if rule else Decimal(0)
    # Whole VND discount, consistent with percentage vouchers.
    discount = (regular * percent / 100).quantize(Decimal(1), rounding=ROUND_DOWN)
    return dict(regular_price=str(regular), unit_price=str(regular - discount),
                discount_percent=str(percent), discount_ends_at=rule.get('ends_at') if rule else None,
                discount_scope=('tier' if rule['tier_codes'] is not None else 'public') if rule else None,
                tier_code=tier['code'] if rule and rule['tier_codes'] is not None else None,
                tier_name=tier['name'] if rule and rule['tier_codes'] is not None else None,
                quoted_at=vn_iso(at))


def public_price(service, customer=None):
    q = quote(service, customer)
    result = {'gia': q['unit_price']}
    if Decimal(q['discount_percent']) > 0:
        result.update(regular_price=q['regular_price'], discount_percent=q['discount_percent'],
                      discount_ends_at=q['discount_ends_at'], discount_label=(
                          'Ưu đãi hạng ' + q['tier_name'] if q['tier_name'] else 'Đang giảm giá'))
    return result


def booked_quote(detail):
    """Legacy rows remain on their old price policy; no inferred promotion/backfill."""
    return detail.price_snapshot or dict(regular_price=str(detail.dichvu.gia),
        unit_price=str(detail.dichvu.gia), discount_percent='0', discount_ends_at=None,
        discount_scope=None, tier_code=None, tier_name=None, quoted_at=None)


def booked_price(detail):
    return _money(booked_quote(detail)['unit_price'])
