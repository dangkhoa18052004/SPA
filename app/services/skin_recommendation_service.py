"""Service suggestions for one stored skin analysis:
Gemini reads the entire active spa service catalog and the customer's skin state (acne, inflammation,
pore congestion, pigmentation/scars), then intelligently selects and explains the top suitable treatments.
No manual mapping table required!
"""
import hashlib
import json
import re
import threading
import time

from flask import current_app

from ..extensions import db
from ..models import DichVu
from . import ai_service, health_screening
from . import skin_analysis_service as skin
from .recommendation_service import serialize_service

CONSENT_VERSION = '2026-11-18'
PROMPT_VERSION = 5
MAX_RESULTS = 3
MAX_CANDIDATES = 9
CACHE_SECONDS = 30 * 60
CACHE_MAX = 500
CALLS_PER_WINDOW, WINDOW_SECONDS = 15, 10 * 60
MAX_REASON, MAX_SUMMARY, MAX_DESCRIPTION, MAX_ADVICE = 280, 400, 350, 220
UNSAFE = re.compile(r'chữa khỏi|khỏi hẳn|khỏi hoàn toàn|dứt điểm|cam kết 100%|đảm bảo khỏi|kê đơn|thuốc kháng sinh'
                    r'|https?://|www\.|[<>{}]', re.I)

MESSAGES = {
    'insufficient': 'Chưa đủ dữ liệu phân loại để gợi ý dịch vụ. Bạn có thể đặt lịch để chuyên viên tư vấn trực tiếp.',
    'no_match': 'Hiện chưa tìm thấy dịch vụ phù hợp trong danh mục. Bạn có thể đặt lịch để được chuyên viên tư vấn.',
}

PROMPT = (
    'Bạn là chuyên gia tư vấn chăm sóc da và thẩm mỹ tại Bin Spa.\n'
    'Dựa trên tình trạng da của khách hàng (kết quả soi da AI) và danh mục dịch vụ thực tế của Spa bên dưới, '
    'hãy đề xuất tối đa 9 ứng viên phù hợp để hệ thống chọn tối đa 3 dịch vụ theo mức độ ưu tiên.\n\n'
    'Quy tắc chọn dịch vụ:\n'
    '1. Chỉ chọn từ danh sách "services" được cung cấp, sử dụng đúng service_id.\n'
    '2. condition_counts và priority_groups là số vùng đã phân loại và thứ tự ưu tiên do hệ thống tính. '
    'Nhóm có nhiều vùng hơn phải được ưu tiên, không mặc định mụn là tình trạng chính. '
    'Nếu sẹo chiếm ưu thế, tìm nhiều ứng viên chăm sóc sẹo phù hợp hơn ứng viên chăm sóc mụn khi danh mục có đủ. '
    'Giữ đúng phân loại: sẹo lõm và sẹo lồi là hai loại riêng; không dùng dịch vụ dành riêng cho sẹo lõm để gợi ý cho sẹo lồi và ngược lại. '
    'Không suy ra loại da, mức độ bệnh hoặc độ nặng chỉ từ số vùng nhận diện. '
    'Chỉ đối chiếu loại có trong type_counts với tên, mô tả và danh mục thực tế của dịch vụ. '
    'mụn viêm/sưng đỏ cần liệu trình làm dịu/kháng viêm; bít tắc/mụn ẩn/đầu đen cần liệu trình làm sạch sâu/lấy nhân mụn; '
    'nám và từng loại sẹo phải được đối chiếu riêng với phạm vi dịch vụ. '
    'Không chọn dịch vụ không có căn cứ phù hợp; không chọn đủ số lượng bằng mọi giá.\n'
    '3. reason: 1-2 câu tiếng Việt ngắn gọn, giọng tư vấn chuyên nghiệp, ân cần. Nêu rõ dịch vụ này giúp ích gì cho tình trạng da '
    '(ví dụ: "Giúp giải phóng bít tắc lỗ chân lông vùng chữ T và làm sạch nhân mụn nhẹ nhàng"). Tuyệt đối không hứa hẹn chữa khỏi 100%, không nhắc đến thuốc kê đơn.\n'
    '4. matched_type_codes: các mã loại thực tế dịch vụ này phù hợp, chỉ lấy từ type_counts. '
    'Mỗi dịch vụ phải có ít nhất một mã; không gán mã sẹo cho dịch vụ chỉ chăm sóc mụn để tăng ưu tiên.\n'
    '5. summary: 1 câu đúc kết hướng chăm sóc, nhắc nhóm đứng đầu priority_groups trước; không mặc định làm sạch mụn.\n'
    '6. health_advice là lời khuyên sức khỏe spa nhập cho dịch vụ. Nếu có customer_declared_health (tình trạng khách tự khai), '
    'KHÔNG chọn dịch vụ mà health_advice nói là không phù hợp, cần tránh hoặc cần bác sĩ cho phép với tình trạng đó.\n'
    '7. Trả về đúng JSON theo schema.\n\n'
    'DỮ LIỆU ĐẦU VÀO:\n'
)

SCHEMA = {
    'type': 'OBJECT',
    'properties': {
        'summary': {'type': 'STRING'},
        'recommendations': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'properties': {
            'service_id': {'type': 'INTEGER'},
            'reason': {'type': 'STRING'},
            'matched_type_codes': {'type': 'ARRAY', 'items': {'type': 'STRING', 'enum': list(skin.TYPE_LABELS)}},
        }, 'required': ['service_id', 'reason', 'matched_type_codes']}},
    },
    'required': ['summary', 'recommendations'],
}

_lock = threading.Lock()
_cache = {}      # (makh, analysis_id, catalog_version, prompt_version) -> (expires_at, data)
_running = set()  # (makh, analysis_id)
_calls = {}      # makh -> [call timestamps]


def reset():
    with _lock:
        _cache.clear()
        _running.clear()
        _calls.clear()


def forget(makh, analysis_id):
    """Drop cached suggestions of a deleted analysis."""
    with _lock:
        for key in [k for k in _cache if k[:2] == (makh, analysis_id)]:
            del _cache[key]


def _service_id(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return int(value) if isinstance(value, str) and value.strip().isdigit() else None


def get_all_active_services():
    """Retrieve all active spa services from DB for Gemini to analyze."""
    services = DichVu.query.filter(DichVu.active.is_(True)).order_by(DichVu.madv).all()
    catalog = []
    for s in services:
        catalog.append({
            'service_id': s.madv,
            'name': s.tendv,
            'category': s.category.name if s.category and s.category.active else 'Chăm sóc da',
            'duration_minutes': s.thoiluong or 60,
            'price': float(s.gia) if s.gia is not None else 0,
            'description': (s.mota or '')[:MAX_DESCRIPTION].strip(),
            'health_advice': (s.health_advice or '')[:MAX_ADVICE].strip() or None,
        })
    version_hash = hashlib.sha256(json.dumps(catalog, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    return services, catalog, version_hash


def _clean_text(text, limit):
    if not isinstance(text, str):
        return None
    text = ' '.join(text.split())
    return text if text and len(text) <= limit and not UNSAFE.search(text) else None


def summarize_skin_condition(result):
    """Count classified evidence without treating unknown or tentative points as acne."""
    lesions = result.get('lesions') or []
    demo = result.get('status') == 'demo'
    type_counts = {}
    for lesion in lesions:
        code = lesion.get('type')
        if code in skin.TYPE_LABELS and (lesion.get('reliable') is True or demo):
            type_counts[code] = type_counts.get(code, 0) + 1
    counts = {'acne': 0, 'pigmentation': 0, 'scar': 0}
    for code, count in type_counts.items():
        counts[_condition_group(code)] += count
    labels = {'acne': 'Mụn', 'pigmentation': 'Nám / tăng sắc tố', 'scar': 'Sẹo'}
    priority = sorted((dict(group=group, label=labels[group], count=count) for group, count in counts.items() if count),
                      key=lambda item: -item['count'])
    leading = [item['label'] for item in priority if item['count'] == priority[0]['count']] if priority else []
    return dict(total_focus_points=len(lesions), classified_points=sum(type_counts.values()),
                unclassified_points=len(lesions) - sum(type_counts.values()), type_counts=type_counts,
                inflammatory_points=sum(type_counts.get(code, 0) for code in ('papule', 'pustule', 'nodule')),
                clogged_pores_and_comedones=sum(type_counts.get(code, 0) for code in ('closed_comedo', 'open_comedo')),
                pigmentation_points=counts['pigmentation'], scar_points=counts['scar'],
                condition_counts=counts, priority_groups=priority, primary_concern=', '.join(leading) or None)


def _condition_group(code):
    group = skin.TYPE_GROUPS[code]
    return 'acne' if group in ('inflammatory', 'non_inflammatory') else group


def _prioritize_recommendations(candidates, findings):
    """Allocate limited slots by observed counts, keeping a dominant concern ahead of secondary ones."""
    counts = findings['condition_counts']
    priority = findings['priority_groups']
    pools = {item['group']: [] for item in priority}
    for candidate in candidates:
        group = max((_condition_group(code) for code in candidate['matched_type_codes']), key=lambda group: counts[group])
        pools[group].append(candidate)
    for pool in pools.values():
        pool.sort(key=lambda candidate: -sum(findings['type_counts'][code] for code in candidate['matched_type_codes']))
    primary = priority[0]['group']
    dominant = len(priority) == 1 or priority[0]['count'] > priority[1]['count']
    selected, used = [], dict.fromkeys(pools, 0)
    while len(selected) < MAX_RESULTS:
        available = [group for group, pool in pools.items() if pool and
                     (not dominant or group == primary or len(selected) - used[primary] < used[primary])]
        if not available:
            break
        group = max(available, key=lambda group: (counts[group] / (used[group] + 1), -used[group]))
        selected.append(pools[group].pop(0))
        used[group] += 1
    return selected


def _ask_gemini(findings, catalog, demo=False, conditions=()):
    # Advice matters only against a declared condition; without one it would just slow Gemini down.
    services = catalog if conditions else [{k: v for k, v in item.items() if k != 'health_advice'} for item in catalog]
    facts = {
        'customer_skin_findings': findings,
        'available_spa_services': services,
    }
    if conditions:  # only the fixed labels; the customer's free-text detail is never sent
        facts['customer_declared_health'] = [health_screening.CONDITIONS[code] for code in conditions]
    if demo:
        facts['mode'] = 'demo'
    response = ai_service.call_gemini({
        'contents': [{'role': 'user', 'parts': [{'text': PROMPT + json.dumps(facts, ensure_ascii=False)}]}],
        'generationConfig': {
            'temperature': 0.2,
            'maxOutputTokens': 2048,
            'responseMimeType': 'application/json',
            'responseSchema': SCHEMA,
        },
    })
    _, parts = ai_service._parts(response)
    text = ''.join(p.get('text', '') for p in parts if isinstance(p, dict)).strip()
    try:
        data = json.loads(re.sub(r'^```(json)?|```$', '', text).strip())
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get('recommendations'), list):
        raise ai_service.AIUpstreamError('Invalid recommendation JSON from Gemini')
    return data


def _start_request(makh, analysis_id):
    now = time.monotonic()
    with _lock:
        if (makh, analysis_id) in _running:
            raise skin.SkinAnalysisError('Đang tìm liệu trình phù hợp, vui lòng chờ trong giây lát.', 409)
        recent = [t for t in _calls.get(makh, []) if now - t < WINDOW_SECONDS]
        if len(recent) >= CALLS_PER_WINDOW:
            raise skin.SkinAnalysisError('Bạn đã yêu cầu nhiều lần, vui lòng đợi ít phút.', 429)
        _calls[makh] = recent + [now]
        _running.add((makh, analysis_id))


def _save_cache(key, data):
    now = time.monotonic()
    with _lock:
        for k in [k for k, (exp, _) in _cache.items() if exp <= now]:
            del _cache[k]
        if len(_cache) >= CACHE_MAX:
            del _cache[min(_cache, key=lambda k: _cache[k][0])]
        _cache[key] = (now + CACHE_SECONDS, data)


def recommend(makh, analysis_id, consent=None, health=None):
    """Generate intelligent service suggestions for a customer skin analysis.

    The customer answers the health question first. Services that use techniques risky for a declared
    condition are removed by code before Gemini sees the catalog; Gemini then reads each service's
    spa-written health_advice against the declared condition labels (the free-text detail is not sent)."""
    row = skin.owned(makh, analysis_id)
    try:
        screening = health_screening.parse(health)
    except health_screening.HealthScreeningError as error:
        raise skin.SkinAnalysisError(error.message, 400)
    result = skin.public_result(row.result)
    demo = result.get('status') == 'demo'
    conditions = screening['conditions']

    base = {
        'analysis_id': row.id,
        'consent_version': CONSENT_VERSION,
        'summary': None,
        'message': None,
        'recommendations': [],
        'demo': demo,
        'health_notice': None,
        'booking_note': health_screening.booking_note(screening),
    }
    if conditions:
        labels = [health_screening.CONDITIONS[c] for c in conditions]
        labels = [labels[0]] + [label[0].lower() + label[1:] for label in labels[1:]]
        declared = ' và '.join(labels) if len(labels) == 2 else '; '.join(labels)
        base['health_notice'] = (
            f'Cảm ơn bạn đã chia sẻ tình trạng sức khỏe ({declared}). '
            'Để an toàn cho bạn, Bin Spa chỉ gợi ý những liệu trình phù hợp hơn và không đưa ra các dịch vụ có thể chưa phù hợp lúc này. '
            'Bạn hãy trò chuyện với nhân viên tư vấn của Bin Spa trước khi đặt lịch nhé. '
            'Thông tin này sẽ được ghi sẵn vào lịch hẹn để kỹ thuật viên chuẩn bị chu đáo cho bạn.')

    services_db, catalog, catalog_version = get_all_active_services()
    if conditions:
        safe = {s.madv for s in services_db if not health_screening.is_risky(s, conditions)}
        services_db = [s for s in services_db if s.madv in safe]
        catalog = [item for item in catalog if item['service_id'] in safe]
    if not services_db:
        return dict(base, status='no_matching_services', message=MESSAGES['no_match'])

    findings = summarize_skin_condition(result)
    if result.get('status') == 'location_only' or findings['classified_points'] == 0:
        return dict(base, status='insufficient_evidence', message=MESSAGES['insufficient'])

    cache_key = (makh, row.id, catalog_version, PROMPT_VERSION, tuple(sorted(conditions)))
    with _lock:
        hit = _cache.get(cache_key)
    if hit and hit[0] > time.monotonic():
        return dict(hit[1], booking_note=base['booking_note'])  # the detail text is not part of the key

    _start_request(makh, row.id)
    try:
        gemini_output = _ask_gemini(findings, catalog, demo=demo, conditions=conditions)
        by_id = {s.madv: s for s in services_db}
        picks = []
        seen = set()
        raw_recs = gemini_output.get('recommendations', [])
        
        for item in raw_recs:
            if not isinstance(item, dict):
                continue
            madv = _service_id(item.get('service_id'))
            matched = item.get('matched_type_codes')
            valid_match = isinstance(matched, list) and matched and all(isinstance(code, str) and code in findings['type_counts'] for code in matched)
            if madv and madv in by_id and madv not in seen and valid_match:
                seen.add(madv)
                svc = by_id[madv]
                reason = _clean_text(item.get('reason'), MAX_REASON)
                if not reason:
                    reason = 'Liệu trình phù hợp cho tình trạng da ghi nhận ở chế độ thử nghiệm.' if demo else 'Liệu trình được khuyên dùng cho tình trạng da hiện tại của bạn.'
                s_dict = serialize_service(svc)
                picks.append({
                    'madv': s_dict['madv'],
                    'tendv': s_dict['tendv'],
                    'gia': s_dict['gia'],
                    'thoiluong': s_dict['thoiluong'],
                    'category_name': s_dict['category_name'],
                    'reason': reason,
                    'health_advice': s_dict['health_advice'] or None,
                    'matched_type_codes': list(dict.fromkeys(matched)),
                    'detail_url': f'/services/{s_dict["madv"]}',
                    'booking_url': f'/appointments/create?service={s_dict["madv"]}',
                })
                if len(picks) >= MAX_CANDIDATES:
                    break

        if raw_recs and not picks:
            raise ai_service.AIUpstreamError('No valid matching services from Gemini recommendations')
        picks = _prioritize_recommendations(picks, findings)
    except ai_service.AINotConfigured:
        raise skin.SkinAnalysisError('Hệ thống gợi ý dịch vụ tạm chưa sẵn sàng. Kết quả soi da vẫn được bảo lưu.', 503)
    except ai_service.AIError as error:
        current_app.logger.warning('skin recommendations: Gemini error for analysis %s: %s', row.id, error.message)
        raise skin.SkinAnalysisError('Chưa tải được gợi ý dịch vụ lúc này. Bạn có thể bấm thử lại.', 502)
    finally:
        with _lock:
            _running.discard((makh, row.id))

    if not picks:
        return dict(base, status='no_matching_services', message=MESSAGES['no_match'])

    summary = _clean_text(gemini_output.get('summary'), MAX_SUMMARY) or 'Các liệu trình dưới đây được đề xuất tối ưu theo tình trạng da của bạn.'
    response_data = dict(base, status='ok', summary=summary, recommendations=picks)
    _save_cache(cache_key, response_data)
    return response_data
