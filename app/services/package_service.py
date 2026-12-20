"""Package purchases and treatment entitlement ledger. Caller owns the transaction."""
from ..time_utils import vn_iso
import calendar
from datetime import datetime, timedelta, time
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import base64
import re

from sqlalchemy import func, and_, or_, case
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.exc import IntegrityError
from flask import current_app

from ..extensions import db
from ..time_utils import vn_now as local_now, vn_naive
from ..models import (GoiDichVu, GoiDichVuItem, GoiDichVuPurchase, TheLieuTrinh,
                      TheLieuTrinhItem, LieuTrinhUsage, DichVu, LichHen)
from .appointment_service import AppointmentValidationError, AppointmentServiceError
from . import loyalty_service as loyalty


def money(value):
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount <= 0 or amount > Decimal('9999999999'):
            raise ValueError()
        if amount != amount.quantize(Decimal('1')):
            raise ValueError()
        return amount.quantize(Decimal('.01'))
    except (ValueError, TypeError, InvalidOperation):
        raise AppointmentValidationError('Giá phải là số tiền VND nguyên dương hợp lệ')


def positive_int(value):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0 or value > 10000:
        raise AppointmentValidationError('Số buổi/thời hạn phải là số nguyên dương')
    return value


def save_package(data, package=None):
    name = str(data.get('tengoi', '')).strip()
    if not name or len(name) > 200:
        raise AppointmentValidationError('Vui lòng nhập tên gói (tối đa 200 ký tự)')
    amount = money(data.get('giagoi'))
    months = data.get('validity_months')
    if months is not None:
        months = positive_int(months)
    if months is not None and months > 120:
        raise AppointmentValidationError('Thời hạn tối đa 120 tháng')
    rows = data.get('items')
    if not isinstance(rows, list) or not rows:
        raise AppointmentValidationError('Gói phải có ít nhất một dịch vụ')
    items, seen, retail, paid_retail = [], set(), Decimal(0), Decimal(0)
    previous_gifts = {item.madv for item in package.items if item.package_unit_value == 0} if package is not None else set()
    for row in rows:
        if not isinstance(row, dict):
            raise AppointmentValidationError('Dịch vụ trong gói không hợp lệ')
        service_id = positive_int(row.get('madv'))
        sessions = positive_int(row.get('total_sessions'))
        service = db.session.get(DichVu, service_id)
        if not service or not service.active or service_id in seen:
            raise AppointmentValidationError('Dịch vụ không tồn tại, ngừng bán hoặc bị lặp')
        price = Decimal(service.gia)
        gift = row.get('is_gift', service_id in previous_gifts)
        if not isinstance(gift, bool):
            raise AppointmentValidationError('Quà tặng phải là boolean')
        if price <= 0:
            raise AppointmentValidationError('Giá lẻ dịch vụ phải lớn hơn 0')
        seen.add(service_id)
        retail += price * sessions
        if not gift:
            paid_retail += price * sessions
        items.append((service, sessions, price, gift))
    if paid_retail <= 0:
        raise AppointmentValidationError('Gói có thu tiền phải có ít nhất một dịch vụ không phải quà tặng')
    active = data.get('active', package.active if package is not None else True)
    if not isinstance(active, bool):
        raise AppointmentValidationError('Active phải là boolean')
    sale_flags = {}
    for field in ('customer_sale_enabled', 'staff_sale_enabled'):
        value = data.get(field, getattr(package, field) if package is not None else True)
        if not isinstance(value, bool):
            raise AppointmentValidationError(f'{field} phải là boolean')
        sale_flags[field] = value
    # Dan do BỔ SUNG danh rieng cho lieu trinh/goi (optional, max 10000 ky tu)
    post_care = data.get('post_care_instructions')
    if post_care is not None:
        post_care = str(post_care).strip()
        if len(post_care) > 10000:
            raise AppointmentValidationError('Dan do lieu trinh toi da 10.000 ky tu')
        post_care = post_care or None
    package = package or GoiDichVu()
    package.tengoi, package.mota = name, str(data.get('mota') or '')
    package.giagoi, package.validity_months, package.active = amount, months, active
    package.customer_sale_enabled = sale_flags['customer_sale_enabled']
    package.staff_sale_enabled = sale_flags['staff_sale_enabled']
    if post_care is not None:
        package.post_care_instructions = post_care
    # Purchase snapshots make editing a sold package safe; records never depend on these rows.
    if package.magoi:
        package.items.clear()
        db.session.flush()
    for service, sessions, price, gift in items:
        unit = Decimal(0) if gift else (amount * price / paid_retail).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        package.items.append(GoiDichVuItem(madv=service.madv, total_sessions=sessions,
            regular_unit_price_snapshot=price, package_unit_value=unit))
    db.session.add(package)
    db.session.flush()
    return package


def package_image(package):
    image = package.anhgoi or next((i.service.anhdichvu for i in sorted(package.items, key=lambda i: i.id or 0)[:1]), None)
    return 'data:image/jpeg;base64,' + base64.b64encode(image).decode('ascii') if image else '/static/images/default-package.svg'


def serialize_package(package):
    retail = sum(i.regular_unit_price_snapshot * i.total_sessions for i in package.items)
    gift_retail = sum(i.regular_unit_price_snapshot * i.total_sessions for i in package.items if i.package_unit_value == 0)
    return dict(magoi=package.magoi, tengoi=package.tengoi, mota=package.mota,
        giagoi=str(package.giagoi), validity_months=package.validity_months, active=package.active,
        customer_sale_enabled=package.customer_sale_enabled, staff_sale_enabled=package.staff_sale_enabled,
        # post_care_instructions: lay tu GoiDichVu hien tai (khong phai snapshot) de dam bao
        # huong dan cham soc luon la ban moi nhat, an toan nhat.
        post_care_instructions=package.post_care_instructions or '',
        regular_total=str(retail), savings=str(retail-package.giagoi), image_url=package_image(package),
        gift_regular_total=str(gift_retail), paid_regular_total=str(retail-gift_retail),
        paid_savings=str(retail-gift_retail-package.giagoi),
        items=[dict(madv=i.madv, tendv=i.service.tendv, total_sessions=i.total_sessions,
            regular_unit_price_snapshot=str(i.regular_unit_price_snapshot),
            package_unit_value=str(i.package_unit_value), is_gift=i.package_unit_value == 0) for i in package.items])


def create_purchase(package_id, customer_id, method, *, sale_channel='customer', branch_id=None):
    # Routes choose the channel; never pass through a value supplied by the client.
    if sale_channel not in ('customer', 'staff'):
        raise AppointmentValidationError('Kênh bán gói không hợp lệ')
    package = GoiDichVu.query.filter_by(magoi=package_id, active=True).with_for_update().first()
    if not package:
        raise AppointmentValidationError('Gói không tồn tại hoặc đã ngừng bán')
    if sale_channel == 'customer' and not package.customer_sale_enabled:
        raise AppointmentValidationError('Gói này hiện không mở bán trực tuyến. Vui lòng liên hệ Bin Spa.')
    if sale_channel == 'staff' and not package.staff_sale_enabled:
        raise AppointmentValidationError('Gói này hiện không mở bán tại quầy.')
    if method not in ('vietqr', 'cash'):
        raise AppointmentValidationError('Chỉ hỗ trợ VietQR hoặc thanh toán tại quầy')
    snapshot = serialize_package(package)
    if not snapshot['items'] or any(not i.service.active for i in package.items):
        raise AppointmentValidationError('Gói chứa dịch vụ đã ngừng cung cấp')
    from . import branch_scope
    # Only counter sales belong to a physical branch. Session balances belong
    # to the customer and are shared across all appointment locations.
    branch_id = branch_scope.for_new(branch_id) if sale_channel == 'staff' else None
    snapshot['sale_channel'] = sale_channel
    purchase = GoiDichVuPurchase(makh=customer_id, magoi=package_id, amount=package.giagoi, branch_id=branch_id,
        payment_method=method, status='pending', snapshot_json=snapshot, created_at=local_now())
    db.session.add(purchase)
    db.session.flush()
    return purchase


def add_months(dt, months):
    year, month = divmod(dt.year * 12 + dt.month - 1 + months, 12)
    return dt.replace(year=year, month=month + 1, day=min(dt.day, calendar.monthrange(year, month + 1)[1]))


def activate_package_purchase(purchase):
    if purchase.status != 'paid':
        raise AppointmentValidationError('Chỉ kích hoạt liệu trình sau khi xác nhận thanh toán')
    existing = TheLieuTrinh.query.filter_by(purchase_id=purchase.id).first()
    if existing:
        return existing
    now = purchase.paid_at or local_now()
    record = TheLieuTrinh(makh=purchase.makh, magoi=purchase.magoi, purchase_id=purchase.id,
        purchased_at=purchase.created_at, activated_at=now,
        expires_at=add_months(now, purchase.snapshot_json['validity_months']) if purchase.snapshot_json['validity_months'] is not None else None, status='active')
    for item in purchase.snapshot_json['items']:
        record.items.append(TheLieuTrinhItem(madv=item['madv'], total_sessions=item['total_sessions'],
            unit_value_snapshot=Decimal(item['package_unit_value']),
            regular_price_snapshot=Decimal(item['regular_unit_price_snapshot'])))
    db.session.add(record)
    db.session.flush()
    from .recommendation_service import record_business_event
    record_business_event(purchase.makh, 'purchase_package', purchase.id, magoi=purchase.magoi)
    return record


def confirm_purchase(purchase_id, amount, external_id=None, method=None, staff_id=None, cash_received=None):
    # The UPDATE obtains a write/row lock before reading status, also on SQLite.
    updated = GoiDichVuPurchase.query.filter_by(id=purchase_id).update(
        {GoiDichVuPurchase.id: GoiDichVuPurchase.id}, synchronize_session=False)
    if not updated:
        raise AppointmentValidationError('Không tìm thấy giao dịch mua gói')
    purchase = GoiDichVuPurchase.query.filter_by(id=purchase_id).populate_existing().one()
    if purchase.status == 'paid':
        return purchase, activate_package_purchase(purchase), False
    if purchase.status != 'pending':
        raise AppointmentValidationError('Giao dịch đã bị hủy hoặc thất bại')
    if loyalty.money(amount) != loyalty.payable(purchase):
        raise AppointmentValidationError('Số tiền thanh toán không khớp giá gói')
    if method and method != 'points' and purchase.payment_method != method:
        raise AppointmentValidationError('Phương thức thanh toán không khớp giao dịch')
    if method == 'points' and (loyalty.payable(purchase) != 0 or not (purchase.loyalty_discount or purchase.reward_discount)):
        raise AppointmentValidationError('Thanh toán bằng điểm yêu cầu số tiền còn lại bằng 0')
    if method == 'points':
        purchase.payment_method = 'points'
    elif loyalty.payable(purchase) == 0:
        raise AppointmentValidationError('Vui lòng chọn Thanh toán bằng điểm')
    if cash_received is not None:
        received = money(cash_received)
        if received < loyalty.payable(purchase):
            raise AppointmentValidationError('Số tiền khách đưa chưa đủ')
        purchase.cash_received = received
    purchase.confirmed_by_staff = staff_id
    purchase.status, purchase.paid_at = 'paid', local_now()
    purchase.external_transaction_id = external_id
    loyalty.finalize_payment(purchase)
    return purchase, activate_package_purchase(purchase), True


def cancel_purchase(purchase_id, customer_id):
    # Same target-row lock as confirmation and loyalty updates, including SQLite.
    purchase = loyalty.lock_target('package_purchase', purchase_id, customer_id)
    if purchase.status == 'cancelled':
        return purchase
    if purchase.status != 'pending':
        raise AppointmentValidationError('Chỉ có thể hủy đơn mua gói đang chờ thanh toán. Gói đã thanh toán không thể hủy tại đây.')
    if purchase.loyalty_discount:
        loyalty.release_points(purchase)
    if purchase.reward_discount:
        loyalty.release_reward(purchase)
    purchase.status = 'cancelled'
    db.session.flush()
    return purchase


def lock_treatment(record_id):
    count = TheLieuTrinh.query.filter_by(mathe=record_id).update(
        {TheLieuTrinh.version: TheLieuTrinh.version + 1}, synchronize_session=False)
    if not count:
        raise AppointmentValidationError('Không tìm thấy liệu trình')
    return TheLieuTrinh.query.filter_by(mathe=record_id).populate_existing().one()


def item_counts(item):
    rows = db.session.query(LieuTrinhUsage.state, func.count(LieuTrinhUsage.id)).filter_by(
        the_item_id=item.id).group_by(LieuTrinhUsage.state).all()
    counts = dict(rows)
    consumed, reserved = counts.get('consumed', 0), counts.get('reserved', 0)
    return dict(consumed=consumed, reserved=reserved,
                available_sessions=item.total_sessions-consumed-reserved)


def effective_item_expiry(item, treatment):
    return item.expires_at if item.source_type == 'gift' or item.expires_at else treatment.expires_at


def is_treatment_item_usable(item, treatment, appointment_date=None):
    """Shared calendar-day validity for listing, reserve and reschedule."""
    day = appointment_date or local_now().date()
    if isinstance(day, datetime):
        day = day.date()
    if (item.source_type not in ('package', 'gift') or item.mathe != treatment.mathe
            or treatment.status == 'cancelled' or not item.service.active):
        return False
    if item.valid_from and day < item.valid_from.date():
        return False
    expiry = effective_item_expiry(item, treatment)
    if expiry and day > expiry.date():
        return False
    if item.source_type != 'gift' and treatment.status == 'expired' and expiry is None:
        return False
    return True


def gift_service(record_id, data, staff):
    """Compatibility for existing internal callers; caller owns the transaction."""
    record, item, _ = gift_service_once(record_id, data, staff)
    return record, item


def gift_service_once(record_id, data, staff, request_key=None):
    if staff.role not in ('admin', 'manager', 'letan') or not staff.trangthai:
        raise AppointmentServiceError('Bạn không có quyền tặng dịch vụ', status_code=403)
    if request_key is not None and (not isinstance(request_key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,64}', request_key)):
        raise AppointmentValidationError('Mã yêu cầu tặng không hợp lệ')
    if request_key is None:
        current_app.logger.warning('Treatment gift without idempotency key; legacy caller')
    record = lock_treatment(record_id)
    if record.status == 'cancelled':
        raise AppointmentValidationError('Liệu trình đã bị hủy')
    if data.get('makh', record.makh) != record.makh:
        raise AppointmentValidationError('Khách hàng không khớp liệu trình')
    if record.customer.trangthai not in ('active', 'offline'):
        raise AppointmentValidationError('Khách hàng không tồn tại hoặc đã ngừng hoạt động')
    existing = TheLieuTrinhItem.query.filter_by(gift_request_key=request_key).first() if request_key else None
    service = db.session.get(DichVu, positive_int(data.get('madv')))
    if not service or (not service.active and existing is None):
        raise AppointmentValidationError('Dịch vụ không tồn tại hoặc đã ngừng hoạt động')
    quantity = positive_int(data.get('total_sessions', data.get('quantity')))
    now, expiry = existing.valid_from if existing else local_now(), None
    if data.get('expires_at') is not None and (not isinstance(data['expires_at'], str) or not data['expires_at'].strip()):
        raise AppointmentValidationError('Ngày hết hạn không hợp lệ')
    if data.get('expires_at') and data.get('validity_days') is not None:
        raise AppointmentValidationError('Chỉ chọn số ngày hoặc ngày hết hạn')
    if data.get('validity_days') is not None:
        expiry = now + timedelta(days=positive_int(data['validity_days']))
    elif data.get('expires_at'):
        try:
            raw = str(data['expires_at'])
            expiry = datetime.fromisoformat(raw.replace('Z', '+00:00'))
            if expiry.tzinfo:
                expiry = vn_naive(expiry)
            if len(raw) == 10:
                expiry = datetime.combine(expiry.date(), time.max)
        except (ValueError, TypeError):
            raise AppointmentValidationError('Ngày hết hạn không hợp lệ')
    if expiry and expiry.date() < now.date() and existing is None:
        raise AppointmentValidationError('Ngày hết hạn phải từ hôm nay trở đi')
    note = data.get('gift_note') or ''
    if not isinstance(note, str) or len(note) > 2000:
        raise AppointmentValidationError('Ghi chú tối đa 2000 ký tự')

    def replay(item):
        # Never replay a key belonging to another action, customer or actor.
        same = (item.source_type == 'gift' and item.mathe == record_id and item.madv == service.madv
                and item.gifted_by_staff == staff.manv and item.total_sessions == quantity
                and item.expires_at == expiry and (item.gift_note or '') == note.strip())
        if not same:
            raise AppointmentServiceError('Mã yêu cầu đã được dùng cho nội dung tặng khác', status_code=409)
        return record, item, True

    if existing:
        return replay(existing)
    item = TheLieuTrinhItem(mathe=record.mathe, madv=service.madv, total_sessions=quantity,
        source_type='gift', valid_from=now, expires_at=expiry, gifted_by_staff=staff.manv,
        gift_note=note.strip(), gift_request_key=request_key, created_at=now,
        unit_value_snapshot=0, regular_price_snapshot=service.gia)
    try:
        with db.session.begin_nested():
            db.session.add(item)
            db.session.flush()
    except IntegrityError:
        existing = TheLieuTrinhItem.query.filter_by(gift_request_key=request_key).first() if request_key else None
        if existing is None:
            raise
        # A competing transaction can have used a different relative-expiry anchor.
        return gift_service_once(record_id, data, staff, request_key)
    return record, item, False


def reserve_usages(appointment, usages, require_item_id=False):
    if not isinstance(usages, list):
        raise AppointmentValidationError('package_usages phải là danh sách')
    seen = set()
    for row in sorted(usages, key=lambda r: str(r.get('mathe', '')) if isinstance(r, dict) else ''):
        if not isinstance(row, dict) or row.get('quantity') != 1 or isinstance(row.get('quantity'), bool):
            raise AppointmentValidationError('Mỗi dịch vụ trong một lịch hẹn dùng đúng 1 buổi')
        if require_item_id and row.get('the_item_id') is None:
            raise AppointmentValidationError('Vui lòng chọn chính xác lượt dịch vụ bằng the_item_id')
        record_id, service_id = positive_int(row.get('mathe')), positive_int(row.get('madv'))
        if service_id in seen or service_id not in {d.madv for d in appointment.chitiet}:
            raise AppointmentValidationError('Dịch vụ liệu trình không thuộc lịch hẹn hoặc bị lặp')
        seen.add(service_id)
        record = lock_treatment(record_id)
        if record.makh != appointment.makh:
            raise AppointmentValidationError('Không được dùng liệu trình của khách hàng khác')
        item_query = TheLieuTrinhItem.query.filter_by(mathe=record_id, madv=service_id)
        if row.get('the_item_id') is not None:
            item = item_query.filter_by(id=positive_int(row['the_item_id'])).first()
        else:
            # Legacy payload: prefer a usable original package entitlement.
            candidates = item_query.order_by(TheLieuTrinhItem.id).all()
            item = next((i for i in candidates if i.source_type == 'package'
                and is_treatment_item_usable(i, record) and is_treatment_item_usable(i, record, appointment.ngaygio)
                and item_counts(i)['available_sessions'] > 0), None)
            if item is None:
                candidates = [i for i in candidates if is_treatment_item_usable(i, record)
                    and is_treatment_item_usable(i, record, appointment.ngaygio) and item_counts(i)['available_sessions'] > 0]
                if len(candidates) > 1:
                    raise AppointmentValidationError('Vui lòng chọn chính xác lượt dịch vụ bằng the_item_id')
                item = candidates[0] if candidates else None
        if not item or item_counts(item)['available_sessions'] < 1:
            raise AppointmentValidationError('Dịch vụ không thuộc liệu trình hoặc đã hết buổi khả dụng')
        if not is_treatment_item_usable(item, record) or not is_treatment_item_usable(item, record, appointment.ngaygio):
            raise AppointmentValidationError('Dịch vụ liệu trình không hoạt động hoặc ngày hẹn ngoài hạn sử dụng')
        db.session.add(LieuTrinhUsage(mathe=record_id, the_item_id=item.id,
            malh=appointment.malh, madv=service_id, state='reserved', reserved_at=local_now()))
        db.session.flush()


def transition_usages(appointment_id, state):
    usages = LieuTrinhUsage.query.filter_by(malh=appointment_id).all()
    for record_id in sorted({u.mathe for u in usages}):
        record = lock_treatment(record_id)
        for usage in usages:
            if usage.mathe == record_id and usage.state == 'reserved':
                usage.state = state
                if state == 'consumed':
                    usage.consumed_at = local_now()
                elif state == 'released':
                    usage.released_at = local_now()
        db.session.flush()
        if record.status not in ('cancelled', 'expired'):
            record.status = 'used_up' if all(item_counts(i)['consumed'] == i.total_sessions for i in record.items) else 'active'


def validate_reschedule(appointment, new_dt):
    for usage in LieuTrinhUsage.query.filter_by(malh=appointment.malh, state='reserved').all():
        record = db.session.get(TheLieuTrinh, usage.mathe)
        if not is_treatment_item_usable(usage.item, record, new_dt):
            raise AppointmentValidationError('Ngày hẹn ngoài hạn sử dụng dịch vụ liệu trình')


def treatment_status_filter(status):
    """SQL equivalent of serialize_treatment's calendar-day status.

    Filter before pagination, including gifts that outlive an expired package.
    Reservations reduce availability, but only consumption exhausts a treatment.
    """
    today = datetime.combine(local_now().date(), time.min)
    tomorrow = today + timedelta(days=1)
    expiry = case((TheLieuTrinhItem.source_type == 'gift', TheLieuTrinhItem.expires_at),
                  else_=func.coalesce(TheLieuTrinhItem.expires_at, TheLieuTrinh.expires_at))
    usable = db.session.query(TheLieuTrinhItem.id).join(DichVu).filter(
        TheLieuTrinhItem.mathe == TheLieuTrinh.mathe,
        TheLieuTrinhItem.source_type.in_(('package', 'gift')), DichVu.active.is_(True),
        or_(TheLieuTrinhItem.valid_from.is_(None), TheLieuTrinhItem.valid_from < tomorrow),
        or_(expiry.is_(None), expiry >= today),
        ~and_(TheLieuTrinhItem.source_type != 'gift', TheLieuTrinh.status == 'expired', expiry.is_(None)),
    ).correlate(TheLieuTrinh)
    consumed = db.session.query(func.count(LieuTrinhUsage.id)).filter(
        LieuTrinhUsage.the_item_id == TheLieuTrinhItem.id,
        LieuTrinhUsage.state == 'consumed').correlate(TheLieuTrinhItem).scalar_subquery()
    remaining = usable.filter(consumed < TheLieuTrinhItem.total_sessions).exists()
    if status == 'cancelled':
        return TheLieuTrinh.status == 'cancelled'
    condition = {'active': remaining, 'used_up': and_(usable.exists(), ~remaining),
                 'expired': ~usable.exists()}[status]
    return and_(TheLieuTrinh.status != 'cancelled', condition)


def treatment_list_options():
    """Load a bounded page without one query per customer/item/purchase."""
    return (joinedload(TheLieuTrinh.customer),
            joinedload(TheLieuTrinh.purchase),
            selectinload(TheLieuTrinh.items).joinedload(TheLieuTrinhItem.service).defer(DichVu.anhdichvu),
            selectinload(TheLieuTrinh.items).joinedload(TheLieuTrinhItem.gift_staff))


def serialize_treatments(records, history=False):
    if not records:
        return []
    # Most receipts contain an immutable image snapshot. Do not join image blobs
    # onto every treatment row; batch only the fallback packages that need them.
    missing_images = {r.magoi for r in records if not r.purchase.snapshot_json.get('image_url')}
    fallback_images = ({p.magoi: package_image(p) for p in GoiDichVu.query.options(
        selectinload(GoiDichVu.items).joinedload(GoiDichVuItem.service)).filter(
        GoiDichVu.magoi.in_(missing_images)).all()} if missing_images else {})
    counts, histories = {}, {}
    query = LieuTrinhUsage.query.filter(LieuTrinhUsage.mathe.in_([r.mathe for r in records]))
    if history:
        for usage in query.order_by(LieuTrinhUsage.id.desc()).all():
            histories.setdefault(usage.mathe, []).append(usage)
            states = counts.setdefault(usage.the_item_id, {'consumed': 0, 'reserved': 0})
            if usage.state in states:
                states[usage.state] += 1
    else:
        for item_id, state, count in query.with_entities(LieuTrinhUsage.the_item_id,
                LieuTrinhUsage.state, func.count(LieuTrinhUsage.id)).filter(
                LieuTrinhUsage.state.in_(('consumed', 'reserved'))).group_by(
                LieuTrinhUsage.the_item_id, LieuTrinhUsage.state).all():
            counts.setdefault(item_id, {'consumed': 0, 'reserved': 0})[state] = count
    return [serialize_treatment(r, history, counts, histories.get(r.mathe, []), fallback_images.get(r.magoi))
            for r in records]


def serialize_treatment(record, history=False, counts=None, usages=None, image_url=None):
    def count_item(item):
        if counts is None:
            return item_counts(item)
        states = counts.get(item.id, {'consumed': 0, 'reserved': 0})
        return dict(**states, available_sessions=item.total_sessions-states['consumed']-states['reserved'])

    result = dict(mathe=record.mathe, makh=record.makh, magoi=record.magoi,
        tengoi=record.purchase.snapshot_json['tengoi'], status=record.status,
        image_url=record.purchase.snapshot_json.get('image_url') or image_url or package_image(record.purchase.package),
        purchased_at=vn_iso(record.purchased_at), activated_at=vn_iso(record.activated_at),
        expires_at=vn_iso(record.expires_at) if record.expires_at is not None else None, items=[dict(id=i.id, madv=i.madv,
        tendv=i.service.tendv, total_sessions=i.total_sessions,
        unit_value_snapshot=str(i.unit_value_snapshot), regular_price_snapshot=str(i.regular_price_snapshot),
        source_type=i.source_type, valid_from=vn_iso(i.valid_from) if i.valid_from else None,
        expires_at=vn_iso(i.expires_at) if i.expires_at else None,
        effective_expires_at=effective_item_expiry(i, record).isoformat() if effective_item_expiry(i, record) else None,
        usable=is_treatment_item_usable(i, record), gifted_by_staff=i.gifted_by_staff,
        gifted_by_name=i.gift_staff.hoten if i.gift_staff else None, gift_note=i.gift_note or '',
        created_at=vn_iso(i.created_at) if i.created_at else None,
        **count_item(i)) for i in record.items])
    if record.status != 'cancelled':
        valid_items = [i for i in result['items'] if i['usable']]
        result['status'] = ('active' if any(i['consumed'] < i['total_sessions'] for i in valid_items)
                            else 'used_up' if valid_items else 'expired')
    if history:
        usage_rows = usages if usages is not None else LieuTrinhUsage.query.filter_by(
            mathe=record.mathe).order_by(LieuTrinhUsage.id.desc()).all()
        appointments = {a.malh: a for a in LichHen.query.options(joinedload(LichHen.nhanvien)).filter(
            LichHen.malh.in_({u.malh for u in usage_rows})).all()} if usage_rows else {}
        result['history'] = [dict(id=u.id, malh=u.malh, madv=u.madv, the_item_id=u.the_item_id,
            source_type=u.item.source_type, tendv=u.item.service.tendv, state=u.state,
            appointment_at=vn_iso(appointments[u.malh].ngaygio) if u.malh in appointments else None,
            technician_name=(appointments[u.malh].nhanvien.hoten
                if u.malh in appointments and appointments[u.malh].nhanvien else None),
            reserved_at=vn_iso(u.reserved_at), consumed_at=vn_iso(u.consumed_at) if u.consumed_at else None,
            released_at=vn_iso(u.released_at) if u.released_at else None)
            for u in usage_rows]
    return result


def paid_package_revenue(start=None, end=None):
    query = db.session.query(func.coalesce(func.sum(GoiDichVuPurchase.payable_amount), 0)).filter(
        GoiDichVuPurchase.status == 'paid')
    if start:
        query = query.filter(GoiDichVuPurchase.paid_at >= start)
    if end:
        query = query.filter(GoiDichVuPurchase.paid_at < end)
    return query.scalar()
