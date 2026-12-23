"""Câu hỏi sức khỏe trước khi AI gợi ý hoặc đặt lịch: kiểm tra câu trả lời và nhận diện kỹ thuật cần lưu ý."""
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import health_screening as hs


def service(name, description=None):
    return SimpleNamespace(tendv=name, mota=description, category=None)


def test_answer_is_required_and_none_cannot_mix_with_conditions():
    for value in (None, {}, {'conditions': 'pregnant'}, {'conditions': []}, {'conditions': ['none', 'allergy']},
                  {'conditions': ['unknown']}, {'conditions': [1]}):
        with pytest.raises(hs.HealthScreeningError):
            hs.parse(value)
    assert hs.parse({'conditions': ['none'], 'detail': 'x'}) == dict(conditions=[], detail='')
    parsed = hs.parse({'conditions': ['allergy', 'allergy'], 'detail': '  dị ứng   <b>tinh dầu</b> ' + 'x' * 300})
    assert parsed['conditions'] == ['allergy'] and '<' not in parsed['detail'] and len(parsed['detail']) == hs.MAX_DETAIL


@pytest.mark.parametrize('name, description, conditions, expected', [
    ('Laser trị nám', None, ['pregnant'], ['laser hoặc ánh sáng cường độ cao']),
    ('Chăm sóc da', 'Peel da hóa học AHA', ['medication'], ['peel hoặc hoạt chất tẩy da']),
    ('Lăn kim tế bào gốc', None, ['skin_condition'], ['kim, vi kim hoặc tiêm']),
    ('Nâng cơ RF', None, ['pregnant'], ['sóng RF, dòng điện hoặc HIFU']),
    ('Massage đá nóng', 'kèm tinh dầu', ['pregnant'], ['nhiệt cao (xông hơi, đá nóng)', 'tinh dầu hoặc thảo dược']),
    ('Massage đá nóng', 'kèm tinh dầu', ['allergy'], ['tinh dầu hoặc thảo dược']),
    ('Laser trị nám', None, ['allergy'], []),        # laser is not an allergy risk
    ('Laser trị nám', None, [], []),                  # nothing declared, nothing flagged
    ('Gội đầu dưỡng sinh', 'Tiệm gội gần nhà', ['pregnant'], []),  # "tiệm" is not an injection
])
def test_risky_techniques_follow_the_declared_conditions(name, description, conditions, expected):
    assert hs.techniques(service(name, description), conditions) == expected


def test_notices_name_the_risky_service_and_advise_staff():
    screening = hs.parse({'conditions': ['pregnant'], 'detail': 'thai 20 tuần'})
    services = [service('Laser trị nám'), service('Gội đầu dưỡng sinh')]
    notice = hs.customer_notice(screening, services)
    assert 'Laser trị nám' in notice and 'Gội đầu' not in notice and 'nhân viên tư vấn' in notice and 'bác sĩ' in notice
    note = hs.staff_note(screening, services, acknowledged=True)
    assert note.startswith('⚠ SỨC KHỎE') and 'thai 20 tuần' in note and 'vẫn xác nhận đặt' in note
    assert hs.customer_notice(hs.parse({'conditions': ['none']}), services) is None


def test_browser_options_match_the_server_codes():
    script = Path(__file__).resolve().parents[1] / 'app' / 'static' / 'js' / 'health-screening.js'
    codes = re.findall(r"\['(\w+)', '", script.read_text(encoding='utf-8'))
    assert codes == list(hs.CONDITIONS)
