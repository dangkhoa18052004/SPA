"""Select a prepaid session from the signed-in customer's treatment ledger."""
import re
from datetime import timedelta

from . import package_service as packages
from .ai_spa_advice import _fold
from ..models import TheLieuTrinh, GoiDichVuPurchase


def available_items(customer_id, when=None):
    records = TheLieuTrinh.query.join(TheLieuTrinh.purchase).options(
        *packages.treatment_list_options()).filter(
        TheLieuTrinh.makh == customer_id, GoiDichVuPurchase.makh == customer_id,
        GoiDichVuPurchase.status == 'paid', TheLieuTrinh.status != 'cancelled'
    ).order_by(TheLieuTrinh.mathe).all()
    items = []
    for record in records:
        for item in record.items:
            if not packages.is_treatment_item_usable(item, record):
                continue
            if when and not packages.is_treatment_item_usable(item, record, when):
                continue
            remaining = packages.item_counts(item)['available_sessions']
            if remaining < 1:
                continue
            expires = packages.effective_item_expiry(item, record)
            items.append(dict(mathe=record.mathe, the_item_id=item.id, madv=item.madv,
                              tendv=item.service.tendv, tengoi=record.purchase.snapshot_json['tengoi'],
                              source_type=item.source_type, total_sessions=item.total_sessions,
                              available_sessions=remaining, expires_on=expires.date().isoformat() if expires else None))
    return items


def request_text(contents, draft_reply):
    """Only customer messages can opt in. Forget the selection after each draft."""
    turns = []
    for entry in contents:
        text = entry['parts'][0]['text']
        if entry['role'] == 'model':
            if text == draft_reply:
                turns.clear()
            continue
        text = _fold(text)
        if re.search(r'\b(khong (?:su )?dung (?:goi|the|combo)|tra le|dat le|mua goi moi)\b', text):
            turns.clear()
            continue
        if re.search(r'\b(goi|combo|lieu trinh|buoi tang|buoi qua tang)\b', text) and re.search(
                r'\b(dat|dung|da mua|dang co|cua toi|cua minh|con lai|chon)\b', text):
            if 'ma luot #' in text and turns:
                turns.append(text)
            else:
                turns = [text]
        elif turns:
            turns.append(text)
    return '\n'.join(turns)


def simple_slot(request, now):
    """Handle common relative-day bookings locally. Leave other dates to Gemini."""
    request = '\n'.join(line for line in request.splitlines() if not line.startswith('toi chon '))
    days = re.findall(r'\b(hom nay|ngay kia|ngay mai)\b', request)
    if not days:
        days = re.findall(r'\bmai\b', request)
    times = re.findall(r'\b(\d{1,2})\s*(?:h|gio|:)\s*(\d{1,2})?\s*(sang|chieu|toi)?\b', request)
    if len(days) != 1 or len(times) != 1 or re.search(r'\d[/-]\d|\btuan\b|ruoi|doi sang|thay doi', request):
        return
    hour, minute, period = times[0]
    hour, minute = int(hour), int(minute or 0)
    if hour > 23 or minute > 59:
        return
    if (1 <= hour <= 6 and not period) or (period in ('chieu', 'toi') and 1 <= hour < 12):
        hour += 12
    offset = {'hom nay': 0, 'ngay kia': 2}.get(days[0], 1)
    return (now + timedelta(days=offset)).replace(hour=hour, minute=minute, second=0, microsecond=0)


def select_item(items, request):
    """Match a named package/service or ask for a specific choice, never default to retail."""
    selected = re.findall(r'\bma luot #(\d+)\b', request)
    if selected:
        return next((item for item in items if str(item['the_item_id']) == selected[-1]), None)
    count = re.search(r'\b(?:combo|goi(?: dich vu)?)\s*(\d+)\s*(?:lan|buoi)\b', request)
    matches = [i for i in items if not count or i['total_sessions'] == int(count[1])]
    for key in ('tengoi', 'tendv'):
        named = [i for i in matches if _fold(i[key]) in request]
        if named:
            matches = named
    if len(matches) == 1 and any(_fold(matches[0][key]) in request for key in ('tengoi', 'tendv')):
        return matches[0]


def options(items):
    if not items:
        return dict(reply='Bạn không có lượt liệu trình còn dùng được vào ngày này. '
                          'Bạn có thể kiểm tra [Liệu trình của tôi](/profile#treatments).',
                    draft=None, guarded=False)
    lines = ['Bạn muốn dùng một buổi của liệu trình nào?']
    for i in items:
        source = 'Quà tặng' if i['source_type'] == 'gift' else i['tengoi']
        expiry = f" · Hạn {i['expires_on']}" if i['expires_on'] else ''
        lines.append(f"{source} · {i['tendv']} · Còn {i['available_sessions']} buổi{expiry} · Mã lượt #{i['the_item_id']}")
    return dict(reply='\n'.join(lines), treatment_options=items, draft=None, guarded=False)
