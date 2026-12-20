"""Resolve booking choices from customer messages and active spa records."""
import re
from datetime import datetime
from ..operations_models import SupportShift

from sqlalchemy.orm import load_only

from ..extensions import db
from ..models import AIBookingDraft, Branch, BranchMembership, NhanVien
from . import appointment_service
from .ai_spa_advice import _fold
from .spa_information import public_locations


DRAFT_REPLY = 'Mình đã tạo bản nháp. Bạn kiểm tra thông tin rồi bấm “Xác nhận đặt lịch” nhé.'
BRANCH_QUESTION = 'Bạn muốn đặt lịch tại cơ sở nào?'
STAFF_LIST = 'Kỹ thuật viên còn trống'


def asks_for_staff(text):
    text = _fold(text)
    return bool(re.search(r'\b(nhan vien|ky thuat vien|ktv|ai)\b', text) and
                re.search(r'\b(nao|liet ke|danh sach|con trong|ranh|co ai|cho toi chon|cho minh chon)\b', text))


def draft_staff_reply(message, history, actor):
    """Handle staff questions against the customer's saved slot, even after a page reload."""
    if actor.get('kind') != 'customer' or not history:
        return
    replies = [h for h in history if isinstance(h, dict) and h.get('role') == 'model']
    if not replies:
        return
    previous = str(replies[-1].get('text') or '')
    text = _fold(message).strip(' .!?')
    # Let the regular booking flow handle changes to the requested place or time.
    if re.search(r'\b(co so|chi nhanh|ngay mai|hom nay|ngay kia|\d{1,2}\s*(?:h|gio|:)\d*)\b', text):
        return
    listing = asks_for_staff(text)
    selecting = re.fullmatch(r'(?:toi |minh )?chon (?:ky thuat vien|nhan vien|ktv) (.+)', text)
    if not listing and not selecting and not previous.startswith(STAFF_LIST):
        return
    latest = next((h for h in reversed(replies) if h.get('draft_id') or h.get('draft')
                   or h.get('text') == DRAFT_REPLY), None)
    if not latest:
        return
    draft_id = latest.get('draft_id')
    if not draft_id and isinstance(latest.get('draft'), dict):
        draft_id = latest['draft'].get('draft_id')
    if not draft_id:
        return
    draft = AIBookingDraft.query.filter_by(id=str(draft_id), makh=actor['makh'], status='draft').first()
    if not draft or draft.expires_at <= appointment_service.vn_now():
        return _ask('Bản nháp không còn hiệu lực. Bạn muốn tạo bản nháp mới không?')
    if not draft.branch_id:
        return
    branch = db.session.get(Branch, draft.branch_id)
    if not branch or not branch.active:
        return _ask('Cơ sở trong bản nháp đã ngừng hoạt động. ' + BRANCH_QUESTION, public_locations())
    rows = appointment_service.get_available_staff_for_booking(
        draft.ngaygio, draft.madv_list, branch_id=draft.branch_id)
    staff = [dict(manv=row['manv'], hoten=row['hoten']) for row in rows if row['available']]
    slot = f'tại {branch.name} lúc {draft.ngaygio:%H:%M ngày %d/%m/%Y}'
    if not staff:
        return _ask(f'Không còn kỹ thuật viên trống {slot}. Bạn muốn đổi giờ không?')
    if not listing:
        choice = selecting[1] if selecting else re.sub(r'^(?:toi |minh )?(?:chon )?(?:so )?', '', text)
        if choice.isdigit() and previous.startswith(STAFF_LIST):
            # A listed technician may have become busy since the previous turn.
            # Resolve the displayed name first, never silently renumber the list.
            line = next((s for s in previous.splitlines() if s.startswith(choice + '. ')), '')
            choice = _fold(line.partition('. ')[2])
        key = re.fullmatch(r'(.+) \(#(\d+)\)', choice)
        if key:
            matches = [s for s in staff if _fold(s['hoten']) == key[1] and str(s['manv']) == key[2]]
        else:
            matches = [s for s in staff if choice and _mentions(_fold(s['hoten']), choice)]
        if len(matches) == 1:
            updated = AIBookingDraft.query.filter_by(id=draft.id, makh=actor['makh'], status='draft').filter(
                AIBookingDraft.expires_at > appointment_service.vn_now()).update(
                {AIBookingDraft.manv: matches[0]['manv']}, synchronize_session=False)
            if not updated:
                return _ask('Bản nháp không còn hiệu lực. Bạn muốn tạo bản nháp mới không?')
            db.session.refresh(draft)
            return dict(reply=DRAFT_REPLY, draft=draft, guarded=False)
        if not selecting and not matches and not re.fullmatch(r'(?:(?:toi |minh )?chon )?(?:so )?\d+', text):
            return
    reply = f'{STAFF_LIST} {slot}. Bạn muốn chọn ai?'
    if not listing:
        reply += ' Vui lòng chọn lại trong danh sách hiện tại.'
    reply += '\n' + '\n'.join(f"{i}. {s['hoten']}" for i, s in enumerate(staff, 1))
    return dict(reply=reply, staff_options=staff, draft=None, guarded=False)


def _mentions(text, name):
    return re.search(r'(?<!\w)' + re.escape(_fold(name)) + r'(?!\w)', text)


def _branch_choice(messages, locations):
    for index in range(len(messages) - 1, -1, -1):
        role, text = messages[index]
        if role != 'user':
            continue
        # The button sends a stable ID. Ordinals refer to the displayed list.
        chosen = re.fullmatch(r'toi chon co so #(\d{1,10}) \(.+\)\.', text)
        if chosen:
            return int(chosen[1])
        previous = messages[index - 1] if index else None
        prompt = previous[1] if previous and previous[0] == 'model' and _fold(BRANCH_QUESTION) in previous[1] else ''
        number = re.search(r'\b(?:co so|chi nhanh)\s*(?:so\s*)?(\d+)\b', text)
        if prompt and not number:
            number = re.fullmatch(r'(?:(?:toi |minh )?chon )?(?:so )?(\d+)[.!]?', text)
        if number:
            n = int(number[1])
            if prompt:
                # A technician may only work at a subset of the listed locations.
                matches = [b['id'] for b in locations if _fold(_option(n, b)) in prompt.splitlines()]
                return matches[0] if len(matches) == 1 else 0
            return locations[n - 1]['id'] if 1 <= n <= len(locations) else 0
        if '?' in text or re.search(r'\b(khong chon|doi co so|co so nao|chi nhanh nao)\b', text):
            continue
        matches = [b['id'] for b in locations if _mentions(text, b['name']) and
                   (prompt or text == _fold(b['name']) or re.search(
                       r'\b(?:chon|chi nhanh|co so|tai|o)\s+' + re.escape(_fold(b['name'])) + r'\b', text))]
        if matches:
            return matches[0] if len(matches) == 1 else 0
    return None


def _staff_choice(messages, requested_name):
    staff = NhanVien.query.options(load_only(NhanVien.manv, NhanVien.hoten)).filter(
        NhanVien.trangthai.is_(True), appointment_service.technician_clause()).all()
    for role, text in reversed(messages):
        if role != 'user':
            continue
        if re.search(r'\b(spa tu (sap )?xep|ai cung duoc|khong chon nhan vien)\b', text):
            return [], False
        explicit = re.search(r'\b(?:nhan vien|ky thuat vien|ktv)\s+(?:ten\s+)?(\S.*)', text)
        name = requested_name if requested_name and _mentions(text, requested_name) else None
        if name:
            exact = [s for s in staff if _fold(s.hoten) == name]
            return exact or [s for s in staff if _mentions(_fold(s.hoten), name)], True
        if explicit:
            target = explicit[1]
            exact = [s for s in staff if _mentions(target, s.hoten)]
            if exact:
                return exact, True
            first = target.split()[0].strip('.,?!')
            if first not in ('nao', 'gi', 'trong', 'con', 'o', 'tai', 'cho', 'tu', 'cung', 'bat', 'khac'):
                return [s for s in staff if _fold(s.hoten).split()[-1] == first], True
        # Also accept a full name without a title, e.g. "đặt với Nguyễn Văn A".
        matches = [s for s in staff if ' ' in s.hoten and _mentions(text, s.hoten)]
        if matches:
            return matches, True
    # An optional name sometimes comes back as literal "null" or an invented
    # placeholder. Only a customer's own words can designate a technician.
    return [], False


def _option(index, branch):
    return f"{index}. {branch['name']}" + (f" – {branch['address']}" if branch['address'] else '')


def _ask(reply, branches=None):
    result = dict(reply=reply, draft=None, guarded=False)
    if branches:
        result['branches'] = [dict(id=b['id'], name=b['name'], address=b['address']) for b in branches]
        result['reply'] += '\n' + '\n'.join(_option(i, b) for i, b in enumerate(branches, 1))
    return result


def resolve(contents, args):
    """Return server-verified tool arguments or a follow-up question, never a guessed branch."""
    messages = []
    staff_question = asks_for_staff(contents[-1]['parts'][0]['text'])
    for item in contents:
        text = item['parts'][0]['text'].strip()
        if item['role'] == 'model' and text == DRAFT_REPLY and not staff_question:
            messages.clear()
        else:
            messages.append((item['role'], _fold(text)))
    locations = public_locations()
    branch_id = _branch_choice(messages, locations)
    if branch_id is not None and not any(b['id'] == branch_id for b in locations):
        return None, _ask('Mình chưa xác định được cơ sở bạn chọn. ' + BRANCH_QUESTION, locations)
    staff, requested = _staff_choice(messages, _fold(args.get('ten_ktv')).strip())
    if requested and not staff:
        return None, _ask('Mình chưa tìm thấy kỹ thuật viên này. Bạn cho mình biết họ tên đầy đủ nhé?')
    if staff and locations:
        memberships = db.session.query(BranchMembership.staff_id, BranchMembership.branch_id).join(
            Branch).filter(Branch.active.is_(True), BranchMembership.staff_id.in_([s.manv for s in staff])).all()
        try:
            when = datetime.fromisoformat(args.get('ngaygio', ''))
        except (ValueError, TypeError):
            when = None
        if when:
            visiting = db.session.query(SupportShift.staff_id, SupportShift.branch_id).filter(
                SupportShift.staff_id.in_([s.manv for s in staff]), SupportShift.shift_id.isnot(None),
                SupportShift.work_date == when.date(), SupportShift.start_time <= when.time(),
                SupportShift.end_time > when.time()).all()
            away = {sid for sid, _ in visiting}
            memberships = [m for m in memberships if m[0] not in away] + visiting
        if branch_id:
            staff = [s for s in staff if (s.manv, branch_id) in memberships]
            if not staff:
                return None, _ask('Kỹ thuật viên bạn chọn không làm ở cơ sở này. Bạn muốn đổi cơ sở hay chọn người khác?')
        else:
            staff = [s for s in staff if any(s.manv == sid for sid, _ in memberships)]
            options = {bid for _, bid in memberships}
            if not options:
                return None, _ask('Kỹ thuật viên này chưa có cơ sở làm việc đang hoạt động. Bạn muốn chọn người khác không?')
            if len(options) == 1:
                branch_id = options.pop()
            else:
                return None, _ask(BRANCH_QUESTION, [b for b in locations if b['id'] in options])
    if len(staff) > 1:
        return None, _ask('Có nhiều kỹ thuật viên phù hợp. Bạn chọn ai trong danh sách này?\n' +
                          '\n'.join(s.hoten for s in staff))
    if not branch_id and len(locations) > 1:
        return None, _ask(BRANCH_QUESTION, locations)
    return {**args, 'branch_id': branch_id, 'manv': staff[0].manv if staff else None}, None
