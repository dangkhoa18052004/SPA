"""Khai báo sức khỏe trước khi AI gợi ý dịch vụ hoặc đặt lịch.

Khách tự khai; hệ thống không đoán. Câu trả lời không lưu vào hồ sơ khách. Nguồn chính để biết dịch vụ có hợp
với tình trạng hay không là lời khuyên sức khỏe spa nhập cho từng dịch vụ (DichVu.health_advice): khách và KTV
luôn thấy lời khuyên đó; khi gợi ý soi da, Gemini đọc nó cùng các tình trạng đã khai (không gửi phần chi tiết tự gõ).
Bảng từ khóa kỹ thuật bên dưới chỉ là lưới an toàn cho dịch vụ có tên/mô tả chứa kỹ thuật rủi ro.
"""
import re

from .ai_spa_advice import _fold

NONE = 'none'
CONDITIONS = {
    'pregnant': 'Đang mang thai',
    'breastfeeding': 'Đang cho con bú',
    'allergy': 'Dị ứng mỹ phẩm, tinh dầu hoặc thành phần',
    'skin_condition': 'Bệnh da, vết thương hở hoặc da đang kích ứng',
    'medication': 'Đang dùng thuốc điều trị (thuốc trị mụn dạng uống, thuốc chống đông...)',
    'recent_procedure': 'Vừa làm thủ thuật thẩm mỹ (tiêm, laser, peel...)',
    'other': 'Tình trạng sức khỏe khác (tim mạch, máy tạo nhịp, động kinh...)',
}
MAX_DETAIL = 200
_ALL = frozenset(CONDITIONS)

# (nhãn kỹ thuật, mẫu trên văn bản không dấu, các tình trạng cần lưu ý)
TECHNIQUES = (
    ('laser hoặc ánh sáng cường độ cao', r'\b(laser|ipl|triet long|anh sang xung)\b', _ALL - {'allergy'}),
    ('peel hoặc hoạt chất tẩy da', r'\b(peel|lot da|tay da chet hoa hoc|aha|bha|retinol|retinoid|tretinoin)\b', _ALL - {'other'}),
    ('kim, vi kim hoặc tiêm', r'\b(vi kim|lan kim|phi kim|cay chi|microneedl\w*|meso\w*|filler|botox|tiem (?:filler|botox|meso|chat|duong|tre hoa))\b', _ALL),
    ('sóng RF, dòng điện hoặc HIFU', r'\b(rf|song cao tan|dien di|vi dong|galvanic|hifu|ultherapy)\b', _ALL - {'allergy', 'medication'}),
    ('nhiệt cao (xông hơi, đá nóng)', r'\b(xong hoi|sauna|da nong|xong nong)\b', {'pregnant', 'skin_condition', 'other'}),
    ('tinh dầu hoặc thảo dược', r'\b(tinh dau|thao duoc|aroma\w*)\b', {'pregnant', 'breastfeeding', 'allergy'}),
)
_PATTERNS = [(label, re.compile(pattern), conditions) for label, pattern, conditions in TECHNIQUES]


class HealthScreeningError(ValueError):
    def __init__(self, message='Vui lòng trả lời câu hỏi sức khỏe trước khi tiếp tục.'):
        super().__init__(message)
        self.message = message


def parse(value):
    """{"conditions": ["pregnant", ...] | ["none"], "detail": "..."} -> dict đã kiểm tra.

    Thiếu câu trả lời hoặc trả lời mâu thuẫn -> HealthScreeningError: AI không được tiếp tục khi chưa hỏi."""
    if not isinstance(value, dict) or not isinstance(value.get('conditions'), list) or not value['conditions']:
        raise HealthScreeningError()
    codes = list(dict.fromkeys(value['conditions']))
    if codes == [NONE]:
        return dict(conditions=[], detail='')
    if NONE in codes or not all(isinstance(code, str) and code in CONDITIONS for code in codes):
        raise HealthScreeningError('Câu trả lời sức khỏe chưa hợp lệ. Vui lòng chọn lại.')
    detail = ' '.join(str(value.get('detail') or '').split())
    detail = re.sub(r'[\[\]<>]', '', detail)[:MAX_DETAIL]
    return dict(conditions=codes, detail=detail)


def _text(service):
    category = getattr(service, 'category', None)
    return _fold(' '.join(filter(None, (service.tendv, service.mota, category.name if category else None))))


def techniques(service, conditions):
    """Nhãn các kỹ thuật trong dịch vụ cần lưu ý với các tình trạng đã khai."""
    if not conditions:
        return []
    text, wanted = _text(service), set(conditions)
    return [label for label, pattern, relevant in _PATTERNS if relevant & wanted and pattern.search(text)]


def is_risky(service, conditions):
    return bool(techniques(service, conditions))


def _declared(screening):
    labels = [CONDITIONS[code] for code in screening['conditions']]
    if screening['detail']:
        labels.append(f'chi tiết: {screening["detail"]}')
    return '; '.join(labels)


def advice_lines(services):
    """Lời khuyên sức khỏe spa đã nhập cho từng dịch vụ, theo thứ tự dịch vụ."""
    lines = []
    for service in services:
        text = ' '.join(str(getattr(service, 'health_advice', None) or '').split())
        if text:
            lines.append(f'{service.tendv}: {text.rstrip(".")}.')
    return lines


def customer_notice(screening, services):
    """Lời cảnh báo cho khách khi đã khai có tình trạng sức khỏe; None nếu không có gì cần cảnh báo."""
    if not screening['conditions']:
        return None
    risky = [f'{s.tendv} (có {", ".join(techniques(s, screening["conditions"]))})'
             for s in services if is_risky(s, screening['conditions'])]
    parts = [f'Bạn cho biết: {_declared(screening)}.']
    if risky:
        parts.append('Dịch vụ cần đặc biệt lưu ý với tình trạng này: ' + '; '.join(risky) + '.')
    advice = advice_lines(services)
    if advice:
        parts.append('Lời khuyên của Bin Spa: ' + ' '.join(advice))
    parts.append('Bin Spa khuyên bạn trao đổi với nhân viên tư vấn trước khi đặt lịch'
                 + (', và hỏi ý kiến bác sĩ nếu đang mang thai hoặc điều trị bệnh' if {'pregnant', 'medication', 'other'} & set(screening['conditions']) else '')
                 + '. Kỹ thuật viên sẽ kiểm tra lại và có thể điều chỉnh hoặc từ chối dịch vụ nếu không an toàn.')
    return ' '.join(parts)


def staff_note(screening, services, acknowledged=False):
    """Dòng ghi chú trên lịch hẹn để kỹ thuật viên đọc trước buổi làm."""
    if not screening['conditions']:
        return 'Sức khỏe: khách khai không có tình trạng cần lưu ý (khai khi đặt qua trợ lý AI).'
    risky = [f'{s.tendv} ({", ".join(techniques(s, screening["conditions"]))})'
             for s in services if is_risky(s, screening['conditions'])]
    note = f'⚠ SỨC KHỎE (khách tự khai khi đặt qua trợ lý AI): {_declared(screening)}.'
    if risky:
        note += ' Dịch vụ cần lưu ý: ' + '; '.join(risky) + '.'
    advice = advice_lines(services)
    if advice:
        note += ' Lời khuyên dịch vụ: ' + ' '.join(advice)
    if acknowledged:
        note += ' Khách đã được cảnh báo, khuyên tư vấn trước và vẫn xác nhận đặt.'
    return note + ' KTV hỏi lại và kiểm tra trước khi làm.'


def booking_note(screening):
    """Ghi chú điền sẵn ở trang đặt lịch sau khi khách xem gợi ý soi da."""
    if not screening['conditions']:
        return ''
    return f'⚠ Sức khỏe (khai khi xem gợi ý soi da): {_declared(screening)}. Cần tư vấn trước khi làm.'
