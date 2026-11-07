"""
Check-in bằng thẻ RFID (ESP32 + RC522).

- UID luôn được chuẩn hóa về dạng "FB:6E:4E:06" trước khi lưu và trước khi tìm.
- Mỗi đầu đọc có khóa riêng (IOT_DEVICE_KEYS); không có khóa hợp lệ thì không xử lý UID.
- Check-in dùng đúng nghiệp vụ sẵn có: lịch chờ/đã xác nhận -> Đang thực hiện + ghi chú Check-in.
- Quét lại là idempotent: lịch đã Đang thực hiện trả "already_checked_in", không ghi thêm gì.
- Nhân viên bấm "Gán thẻ" tạo một yêu cầu chờ; lần quét kế tiếp trên đầu đọc đó gán thẻ cho khách,
  không ai phải gõ UID bằng tay.
"""
import hmac
import re
from datetime import datetime, time, timedelta

from flask import current_app
from sqlalchemy import inspect, or_
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import AppointmentStatus, CustomerRFIDCard, KhachHang, LichHen, RFIDEnrollment
from .appointment_service import CUSTOMER_EDITABLE_STATUSES, _lock_appointment, mark_checked_in, vn_now

UID_BYTE_LENGTHS = (4, 7, 10)  # ISO 14443-A single/double/triple size UID
DEVICE_ID_RE = re.compile(r'^[A-Za-z0-9_.-]{1,64}$')
MIN_DEVICE_KEY_LENGTH = 16
_UID_SEPARATORS = re.compile(r'[\s:\-]')
_HEX = re.compile(r'^[0-9A-F]+$')
CARD_TRANSITIONS = {
    'active': {'locked', 'lost', 'revoked'},
    'locked': {'active', 'lost', 'revoked'},
}
CHECKIN_OPEN = tuple(CUSTOMER_EDITABLE_STATUSES)


class RFIDError(Exception):
    def __init__(self, code, message, http_status=400, **extra):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.extra = extra

    def payload(self):
        return dict(success=False, status=self.code, message=self.message, **self.extra)


# ---------------------------------------------------------------- UID & devices

def normalize_uid(raw):
    """'fb6e4e06', 'fb-6e-4e-06', 'FB 6E 4E 06' -> 'FB:6E:4E:06'. Sai định dạng -> invalid_uid."""
    if not isinstance(raw, str) or len(raw) > 64:
        raise RFIDError('invalid_uid', 'UID thẻ không hợp lệ')
    compact = _UID_SEPARATORS.sub('', raw.strip()).upper()
    if not compact or len(compact) % 2 or not _HEX.match(compact) or len(compact) // 2 not in UID_BYTE_LENGTHS:
        raise RFIDError('invalid_uid', 'UID thẻ không hợp lệ')
    return ':'.join(compact[i:i + 2] for i in range(0, len(compact), 2))


def device_keys():
    """IOT_DEVICE_KEYS="ID=khóa,ID2=khóa2" -> {ID: khóa}. Mục sai hoặc khóa quá ngắn bị bỏ qua."""
    keys = {}
    for part in str(current_app.config.get('IOT_DEVICE_KEYS') or '').split(','):
        if not part.strip():
            continue
        device, sep, key = part.strip().partition('=')
        device, key = device.strip(), key.strip()
        if not sep or not DEVICE_ID_RE.match(device) or len(key) < MIN_DEVICE_KEY_LENGTH:
            current_app.logger.warning('IOT_DEVICE_KEYS: bỏ qua một mục không hợp lệ '
                                       '(cần DEVICE_ID=khóa, khóa tối thiểu %s ký tự)', MIN_DEVICE_KEY_LENGTH)
            continue
        keys[device] = key
    return keys


def require_iot_enabled():
    keys = device_keys()
    if not keys:
        raise RFIDError('iot_disabled', 'Chưa cấu hình thiết bị IoT', 503)
    return keys


def authenticate_device(device_id, supplied_key):
    keys = require_iot_enabled()
    expected = keys.get(device_id or '')
    supplied = (supplied_key or '').encode()
    # So sánh hằng thời gian, kể cả khi device_id không tồn tại.
    matches = hmac.compare_digest((expected or '\0' * 32).encode(), supplied)
    if expected is None or not matches:
        raise RFIDError('device_unauthorized', 'Thiết bị không được phép', 401)


# ---------------------------------------------------------------- serializers

def _iso(value):
    return value.isoformat(timespec='seconds') + 'Z' if value else None


def card_dict(card):
    return dict(id=card.id, makh=card.makh, uid=card.uid, status=card.status, created_at=_iso(card.created_at),
                updated_at=_iso(card.updated_at), revoked_at=_iso(card.revoked_at), last_used_at=_iso(card.last_used_at))


def enrollment_dict(enrollment):
    status = enrollment.status
    seconds_left = 0
    if status == 'pending':
        seconds_left = max(0, int((enrollment.expires_at - datetime.utcnow()).total_seconds()))
        if not seconds_left:
            status = 'expired'
    return dict(id=enrollment.id, makh=enrollment.makh, device_id=enrollment.device_id, status=status,
                seconds_left=seconds_left, uid=enrollment.uid, card_id=enrollment.card_id, error=enrollment.error,
                created_at=_iso(enrollment.created_at), expires_at=_iso(enrollment.expires_at))


def appointment_brief(apt):
    return dict(id=apt.malh, status=apt.trangthai, status_vi=AppointmentStatus.to_vietnamese(apt.trangthai),
                time=apt.ngaygio.isoformat(timespec='minutes'),
                staff=apt.nhanvien.hoten if apt.nhanvien else None,
                services=[ct.dichvu.tendv for ct in apt.chitiet if ct.dichvu])


def customer_brief(customer):
    return dict(id=customer.makh, name=customer.hoten)


# ---------------------------------------------------------------- card management (staff)

def _customer_or_404(makh):
    customer = db.session.get(KhachHang, makh)
    if not customer:
        raise RFIDError('customer_not_found', 'Không tìm thấy khách hàng', 404)
    return customer


def _held_card(uid):
    return CustomerRFIDCard.query.filter(CustomerRFIDCard.uid == uid,
                                         CustomerRFIDCard.status.in_(CustomerRFIDCard.HELD_STATUSES)).first()


def held_cards_by_customer(makh_list=None):
    # The desk/customer list remains usable before the optional RFID migration.
    if not inspect(db.session.connection()).has_table(CustomerRFIDCard.__tablename__):
        current_app.logger.warning('RFID schema not ready; customer list omits card information')
        return {}
    query = CustomerRFIDCard.query.filter(CustomerRFIDCard.status.in_(CustomerRFIDCard.HELD_STATUSES))
    if makh_list is not None:
        query = query.filter(CustomerRFIDCard.makh.in_(makh_list))
    return {card.makh: card for card in query.order_by(CustomerRFIDCard.id).all()}


def customer_cards(makh):
    _customer_or_404(makh)
    cards = (CustomerRFIDCard.query.filter_by(makh=makh)
             .order_by(CustomerRFIDCard.created_at.desc(), CustomerRFIDCard.id.desc()).all())
    pending = (RFIDEnrollment.query.filter(RFIDEnrollment.makh == makh, RFIDEnrollment.status == 'pending',
                                           RFIDEnrollment.expires_at > datetime.utcnow())
               .order_by(RFIDEnrollment.id.desc()).first())
    current = next((c for c in cards if c.status in CustomerRFIDCard.HELD_STATUSES), None)
    return dict(cards=[card_dict(c) for c in cards], current=card_dict(current) if current else None,
                enrollment=enrollment_dict(pending) if pending else None)


def assign_card(makh, raw_uid, actor_id=None, commit=True):
    """Gán/đổi thẻ: thẻ mới thành thẻ duy nhất đang dùng của khách, thẻ cũ chuyển sang 'revoked' (giữ lịch sử)."""
    uid = normalize_uid(raw_uid)
    _customer_or_404(makh)
    now = datetime.utcnow()
    holder = _held_card(uid)
    if holder and holder.makh != makh:
        raise RFIDError('card_in_use', 'Thẻ này đang được gán cho khách hàng khác', 409)
    for old in CustomerRFIDCard.query.filter(CustomerRFIDCard.makh == makh,
                                             CustomerRFIDCard.status.in_(CustomerRFIDCard.HELD_STATUSES)).all():
        if holder is None or old.id != holder.id:
            old.status, old.updated_at, old.revoked_at = 'revoked', now, now
    card = holder
    if card is None:
        card = CustomerRFIDCard(makh=makh, uid=uid, status='active', assigned_by=actor_id, created_at=now, updated_at=now)
        db.session.add(card)
    elif card.status != 'active':
        card.status, card.updated_at = 'active', now
    try:
        db.session.flush()
        if commit:
            db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise RFIDError('card_in_use', 'Thẻ này đang được gán cho khách hàng khác', 409)
    return card


def set_card_status(card_id, status, makh=None):
    if status not in CustomerRFIDCard.STATUSES:
        raise RFIDError('validation_error', 'Trạng thái thẻ không hợp lệ')
    card = CustomerRFIDCard.query.filter_by(id=card_id).with_for_update().first()
    if not card or (makh is not None and card.makh != makh):
        raise RFIDError('card_not_found', 'Không tìm thấy thẻ', 404)
    if card.status == status:
        db.session.rollback()
        return card
    if status not in CARD_TRANSITIONS.get(card.status, ()):
        raise RFIDError('card_inactive', 'Thẻ đã gỡ hoặc báo mất, không thể dùng lại. Hãy gán lại thẻ.', 409)
    now = datetime.utcnow()
    card.status, card.updated_at = status, now
    if status in ('lost', 'revoked'):
        card.revoked_at = now
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise RFIDError('card_in_use', 'Thẻ này đang được gán cho khách hàng khác', 409)
    return card


# ---------------------------------------------------------------- enrollment (gán thẻ bằng cách quét)

def start_enrollment(makh, device_id=None, actor_id=None):
    _customer_or_404(makh)
    keys = require_iot_enabled()
    if device_id and device_id not in keys:
        raise RFIDError('validation_error', 'Đầu đọc không tồn tại', 400)
    now = datetime.utcnow()
    # Mỗi đầu đọc chỉ có một yêu cầu chờ, để lần quét kế tiếp không bao giờ mơ hồ.
    overlapping = RFIDEnrollment.query.filter(RFIDEnrollment.status == 'pending')
    if device_id:
        overlapping = overlapping.filter(or_(RFIDEnrollment.device_id == device_id, RFIDEnrollment.device_id.is_(None)))
    overlapping.update({RFIDEnrollment.status: 'cancelled', RFIDEnrollment.error: 'superseded',
                        RFIDEnrollment.completed_at: now}, synchronize_session=False)
    timeout = max(10, int(current_app.config.get('RFID_ENROLL_TIMEOUT_SECONDS', 60)))
    enrollment = RFIDEnrollment(makh=makh, device_id=device_id or None, status='pending', requested_by=actor_id,
                                created_at=now, expires_at=now + timedelta(seconds=timeout))
    db.session.add(enrollment)
    db.session.commit()
    return enrollment


def get_enrollment(enrollment_id):
    enrollment = db.session.get(RFIDEnrollment, enrollment_id)
    if not enrollment:
        raise RFIDError('enrollment_not_found', 'Không tìm thấy yêu cầu gán thẻ', 404)
    return enrollment


def cancel_enrollment(enrollment_id):
    enrollment = get_enrollment(enrollment_id)
    updated = RFIDEnrollment.query.filter_by(id=enrollment_id, status='pending').update(
        {RFIDEnrollment.status: 'cancelled', RFIDEnrollment.completed_at: datetime.utcnow()}, synchronize_session=False)
    db.session.commit()
    if updated:
        db.session.refresh(enrollment)
    return enrollment


def _complete_enrollment(uid, device_id):
    """Nếu có yêu cầu gán thẻ đang chờ cho đầu đọc này: gán thẻ vừa quét và trả kết quả cho thiết bị."""
    now = datetime.utcnow()
    candidate = (RFIDEnrollment.query.filter(
        RFIDEnrollment.status == 'pending', RFIDEnrollment.expires_at > now,
        or_(RFIDEnrollment.device_id == device_id, RFIDEnrollment.device_id.is_(None)))
        .order_by(RFIDEnrollment.created_at.desc(), RFIDEnrollment.id.desc()).first())
    if not candidate:
        return None
    # Giành yêu cầu bằng UPDATE có điều kiện: hai lần quét đồng thời chỉ một lần gán được.
    claimed = RFIDEnrollment.query.filter_by(id=candidate.id, status='pending').update(
        {RFIDEnrollment.status: 'completed', RFIDEnrollment.completed_at: now, RFIDEnrollment.uid: uid},
        synchronize_session=False)
    if not claimed:
        db.session.rollback()
        return None
    enrollment = RFIDEnrollment.query.filter_by(id=candidate.id).populate_existing().one()
    try:
        card = assign_card(enrollment.makh, uid, actor_id=enrollment.requested_by, commit=False)
    except RFIDError as error:
        db.session.rollback()
        RFIDEnrollment.query.filter_by(id=candidate.id).update(
            {RFIDEnrollment.status: 'failed', RFIDEnrollment.error: error.code, RFIDEnrollment.uid: uid,
             RFIDEnrollment.completed_at: now}, synchronize_session=False)
        db.session.commit()
        raise RFIDError(error.code, error.message, error.http_status)
    enrollment.card_id = card.id
    customer = db.session.get(KhachHang, enrollment.makh)
    db.session.commit()
    return 200, dict(success=True, status='card_assigned', message='Đã gán thẻ cho khách hàng',
                     customer=customer_brief(customer), card=dict(id=card.id, uid=card.uid, status=card.status))


# ---------------------------------------------------------------- check-in (thiết bị)

def process_scan(raw_uid, device_id, now=None):
    """Xử lý một lần quét thẻ của thiết bị đã xác thực. Trả (http_status, payload)."""
    uid = normalize_uid(raw_uid)
    assigned = _complete_enrollment(uid, device_id)
    if assigned:
        return assigned
    card = _held_card(uid)
    if not card:
        if CustomerRFIDCard.query.filter_by(uid=uid).first():
            raise RFIDError('card_inactive', 'Thẻ đã bị gỡ hoặc báo mất', 403)
        raise RFIDError('card_not_registered', 'Thẻ chưa được đăng ký', 404)
    if card.status != 'active':
        raise RFIDError('card_inactive', 'Thẻ đang bị khóa', 403)
    customer = db.session.get(KhachHang, card.makh)
    if not customer:
        raise RFIDError('customer_not_found', 'Không tìm thấy khách hàng của thẻ', 404)
    return _check_in(customer, card, device_id, now or vn_now())


def _outcome(http_status, status, message, customer, apt=None, success=False, **extra):
    payload = dict(success=success, status=status, message=message, customer=customer_brief(customer),
                   appointment=appointment_brief(apt) if apt else None, **extra)
    return http_status, payload


def _check_in(customer, card, device_id, now):
    before = timedelta(minutes=max(0, int(current_app.config.get('RFID_CHECKIN_BEFORE_MINUTES', 30))))
    after = timedelta(minutes=max(0, int(current_app.config.get('RFID_CHECKIN_AFTER_MINUTES', 30))))
    earliest, latest = now - after, now + before  # lịch có giờ hẹn trong khoảng này được check-in
    day_start = datetime.combine(now.date(), time.min)
    day_end = day_start + timedelta(days=1)
    rows = (LichHen.query.filter(LichHen.makh == customer.makh,
                                 LichHen.ngaygio >= min(day_start, earliest),
                                 LichHen.ngaygio <= max(day_end, latest))
            .order_by(LichHen.ngaygio, LichHen.malh).all())

    # Lịch phù hợp nhất = lịch (chưa check-in hoặc đã check-in) có giờ hẹn gần lúc quét nhất trong khung.
    in_window = [a for a in rows if earliest <= a.ngaygio <= latest
                 and a.trangthai in CHECKIN_OPEN + (AppointmentStatus.IN_PROGRESS,)]
    if in_window:
        target = min(in_window, key=lambda a: (abs((a.ngaygio - now).total_seconds()), a.ngaygio, a.malh))
        return _check_in_locked(target.malh, customer, card, device_id, now)

    today = [a for a in rows if day_start <= a.ngaygio < day_end]
    started = [a for a in today if a.trangthai == AppointmentStatus.IN_PROGRESS]
    if started:
        return _outcome(200, 'already_checked_in', 'Khách đã check-in trước đó', customer, started[-1], success=True)
    upcoming = [a for a in today if a.trangthai in CHECKIN_OPEN and a.ngaygio > latest]
    if upcoming:
        apt = upcoming[0]
        return _outcome(409, 'too_early', f'Quá sớm, check-in mở lúc {apt.ngaygio - before:%H:%M}', customer, apt,
                        checkin_opens_at=(apt.ngaygio - before).isoformat(timespec='minutes'))
    missed = [a for a in today if a.trangthai in CHECKIN_OPEN and a.ngaygio < earliest]
    if missed:
        return _outcome(409, 'too_late', 'Đã quá giờ check-in của lịch hẹn', customer, missed[-1])
    completed = [a for a in today if a.trangthai == AppointmentStatus.COMPLETED]
    if completed:
        return _outcome(409, 'appointment_completed', 'Lịch hẹn hôm nay đã hoàn thành', customer, completed[-1])
    cancelled = [a for a in today if a.trangthai == AppointmentStatus.CANCELLED]
    if cancelled:
        return _outcome(409, 'appointment_cancelled', 'Lịch hẹn hôm nay đã bị hủy', customer, cancelled[-1])
    return _outcome(404, 'no_appointment', 'Khách không có lịch hẹn hôm nay', customer)


def _check_in_locked(malh, customer, card, device_id, now):
    try:
        apt = _lock_appointment(malh)  # khóa dòng; request đồng thời phải chờ rồi đọc lại trạng thái mới
        status = apt.trangthai
        if status == AppointmentStatus.IN_PROGRESS:
            db.session.rollback()
            return _outcome(200, 'already_checked_in', 'Khách đã check-in trước đó', customer, apt, success=True)
        if status == AppointmentStatus.COMPLETED:
            db.session.rollback()
            return _outcome(409, 'appointment_completed', 'Lịch hẹn đã hoàn thành', customer, apt)
        if status not in CHECKIN_OPEN:
            db.session.rollback()
            return _outcome(409, 'appointment_cancelled', 'Lịch hẹn đã bị hủy', customer, apt)
        mark_checked_in(apt, now, f'thẻ RFID {device_id}')
        card.last_used_at = datetime.utcnow()
        db.session.commit()
    except RFIDError:
        raise
    except Exception:
        db.session.rollback()
        current_app.logger.error('Lỗi check-in RFID lịch #%s', malh, exc_info=True)
        raise RFIDError('server_error', 'Lỗi hệ thống khi check-in', 500)
    late = int((now - apt.ngaygio).total_seconds() // 60)
    return _outcome(200, 'checked_in', 'Check-in thành công' + (f' (trễ {late} phút)' if late > 0 else ''),
                    customer, apt, success=True, checked_in_at=now.isoformat(timespec='seconds'))
