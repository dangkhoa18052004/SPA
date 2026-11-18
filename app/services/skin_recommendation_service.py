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
from . import ai_service
from . import skin_analysis_service as skin
from .recommendation_service import serialize_service

CONSENT_VERSION = '2026-11-18'
PROMPT_VERSION = 3
MAX_RESULTS = 3
CACHE_SECONDS = 30 * 60
CACHE_MAX = 500
CALLS_PER_WINDOW, WINDOW_SECONDS = 15, 10 * 60
MAX_REASON, MAX_SUMMARY, MAX_DESCRIPTION = 280, 400, 350
UNSAFE = re.compile(r'chữa khỏi|khỏi hẳn|khỏi hoàn toàn|dứt điểm|cam kết 100%|đảm bảo khỏi|kê đơn|thuốc kháng sinh'
                    r'|https?://|www\.|[<>{}]', re.I)

MESSAGES = {
    'insufficient': 'Chưa đủ dữ liệu nốt mụn để gợi ý dịch vụ. Bạn có thể đặt lịch để chuyên viên tư vấn trực tiếp.',
    'no_match': 'Hiện chưa tìm thấy dịch vụ phù hợp trong danh mục. Bạn có thể đặt lịch để được chuyên viên tư vấn.',
}

PROMPT = (
    'Bạn là chuyên gia tư vấn chăm sóc da và thẩm mỹ tại Bin Spa.\n'
    'Dựa trên tình trạng da của khách hàng (kết quả soi da AI) và danh mục dịch vụ thực tế của Spa bên dưới, '
    'hãy chọn tối đa 3 dịch vụ phù hợp nhất để hỗ trợ cải thiện tình trạng da cho khách hàng.\n\n'
    'Quy tắc chọn dịch vụ:\n'
    '1. Chỉ chọn từ danh sách "services" được cung cấp, sử dụng đúng service_id.\n'
    '2. Ưu tiên dịch vụ giải quyết đúng tình trạng chính của khách: '
    'mụn viêm/sưng đỏ cần liệu trình làm dịu/kháng viêm; bít tắc/mụn ẩn/đầu đen cần liệu trình làm sạch sâu/lấy nhân mụn; '
    'thâm nám/sẹo cần liệu trình phục hồi/peel/laser tái tạo.\n'
    '3. reason: 1-2 câu tiếng Việt ngắn gọn, giọng tư vấn chuyên nghiệp, ân cần. Nêu rõ dịch vụ này giúp ích gì cho tình trạng da '
    '(ví dụ: "Giúp giải phóng bít tắc lỗ chân lông vùng chữ T và làm sạch nhân mụn nhẹ nhàng"). Tuyệt đối không hứa hẹn chữa khỏi 100%, không nhắc đến thuốc kê đơn.\n'
    '4. summary: 1 câu đúc kết tổng quan về hướng chăm sóc da cho khách.\n'
    '5. Trả về đúng JSON theo schema.\n\n'
    'DỮ LIỆU ĐẦU VÀO:\n'
)

SCHEMA = {
    'type': 'OBJECT',
    'properties': {
        'summary': {'type': 'STRING'},
        'recommendations': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'properties': {
            'service_id': {'type': 'INTEGER'},
            'reason': {'type': 'STRING'},
        }, 'required': ['service_id', 'reason']}},
    },
    'required': ['summary', 'recommendations'],
}

_lock = threading.Lock()
_cache = {}      # (makh, analysis_id, catalog_version) -> (expires_at, data)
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
        })
    version_hash = hashlib.sha256(json.dumps(catalog, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    return services, catalog, version_hash


def _clean_text(text, limit):
    if not isinstance(text, str):
        return None
    text = ' '.join(text.split())
    return text if text and len(text) <= limit and not UNSAFE.search(text) else None


def summarize_skin_condition(result):
    """Summarize customer's skin condition into structured findings for Gemini."""
    lesions = result.get('lesions') or []
    total = len(lesions)
    
    inflammatory_count = 0
    non_inflammatory_count = 0
    pigmentation_count = 0
    scar_count = 0
    
    # Analyze by condition group
    for l in lesions:
        t = (l.get('type') or l.get('group') or l.get('guess_type') or '').lower()
        if t in ('papule', 'pustule', 'nodule', 'inflammatory'):
            inflammatory_count += 1
        elif t in ('closed_comedo', 'open_comedo', 'non_inflammatory'):
            non_inflammatory_count += 1
        elif 'melasma' in t or 'pigment' in t or 'freckle' in t:
            pigmentation_count += 1
        elif 'scar' in t:
            scar_count += 1
        else:
            non_inflammatory_count += 1

    findings = {
        'total_focus_points': total,
        'inflammatory_points': inflammatory_count,
        'clogged_pores_and_comedones': non_inflammatory_count,
        'pigmentation_points': pigmentation_count,
        'scar_points': scar_count,
        'primary_concern': 'Mụn viêm, sưng đỏ' if inflammatory_count >= non_inflammatory_count and inflammatory_count > 0 else 'Bít tắc bã nhờn, mụn cám, mụn ẩn',
    }
    return findings


def _ask_gemini(findings, catalog, demo=False):
    facts = {
        'customer_skin_findings': findings,
        'available_spa_services': catalog,
    }
    if demo:
        facts['mode'] = 'demo'
    response = ai_service.call_gemini({
        'contents': [{'role': 'user', 'parts': [{'text': PROMPT + json.dumps(facts, ensure_ascii=False)}]}],
        'generationConfig': {
            'temperature': 0.2,
            'maxOutputTokens': 1024,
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


def recommend(makh, analysis_id, consent=None):
    """Generate intelligent service suggestions for a customer skin analysis."""
    row = skin.owned(makh, analysis_id)
    result = skin.public_result(row.result)
    demo = result.get('status') == 'demo'
    
    base = {
        'analysis_id': row.id,
        'consent_version': CONSENT_VERSION,
        'summary': None,
        'message': None,
        'recommendations': [],
        'demo': demo,
    }
    
    services_db, catalog, catalog_version = get_all_active_services()
    if not services_db:
        return dict(base, status='no_matching_services', message=MESSAGES['no_match'])
        
    findings = summarize_skin_condition(result)
    if result.get('status') == 'location_only' or findings['total_focus_points'] == 0:
        return dict(base, status='insufficient_evidence', message=MESSAGES['insufficient'])

    cache_key = (makh, row.id, catalog_version)
    with _lock:
        hit = _cache.get(cache_key)
    if hit and hit[0] > time.monotonic():
        return hit[1]

    _start_request(makh, row.id)
    try:
        gemini_output = _ask_gemini(findings, catalog, demo=demo)
        by_id = {s.madv: s for s in services_db}
        picks = []
        seen = set()
        raw_recs = gemini_output.get('recommendations', [])
        
        for item in raw_recs:
            if not isinstance(item, dict):
                continue
            madv = _service_id(item.get('service_id'))
            if madv and madv in by_id and madv not in seen:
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
                    'detail_url': f'/services/{s_dict["madv"]}',
                    'booking_url': f'/appointments/create?service={s_dict["madv"]}',
                })
                if len(picks) >= MAX_RESULTS:
                    break

        if raw_recs and not picks:
            raise ai_service.AIUpstreamError('No valid matching services from Gemini recommendations')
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
