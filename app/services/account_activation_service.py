"""Online activation of counter profiles (khachhang.trangthai='offline').

Flow: phone check -> form prefilled from the profile (name editable, phone
locked server-side) -> email OTP -> the existing record becomes 'active'.
"""
import hashlib
import secrets
from datetime import timedelta

from markupsafe import escape
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..models import CustomerAccountActivation, CustomerOtpRegistration, KhachHang
from ..time_utils import vn_now
from ..utils import generate_code

TOKEN_TTL = timedelta(minutes=30)
OTP_TTL = timedelta(minutes=10)
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN = timedelta(seconds=60)
OTP_MAX_SENDS = 5
ACCOUNT_STATUSES = ('active', 'pending', 'blocked')


class ActivationError(Exception):
    def __init__(self, message, status=400, code='invalid', **extra):
        super().__init__(message)
        self.message, self.status, self.code, self.extra = message, status, code, extra


def valid_phone(value):
    return isinstance(value, str) and value.isascii() and value.isdecimal() and 10 <= len(value) <= 15


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def phone_status(sdt):
    """Classify a phone for the register flow. Never returns profile data."""
    customer = KhachHang.query.filter_by(sdt=sdt).first()
    if not customer:
        return 'new'
    if customer.trangthai == 'offline':
        return 'activation_required'
    if customer.trangthai in ACCOUNT_STATUSES:
        return 'account_exists'
    return 'contact_spa'  # offline_blocked or unknown legacy states


def start_session(sdt):
    """Open an activation session for a counter profile (no account yet).

    Returns the profile name for prefill and a short-lived token that binds the
    form and OTP steps to this exact record. Starting again replaces any
    earlier unfinished session for the same profile.
    """
    customer = db.session.execute(select(KhachHang).filter_by(sdt=sdt).with_for_update()).scalar_one_or_none()
    if not customer or customer.trangthai != 'offline':
        db.session.rollback()
        raise ActivationError('Số điện thoại này không có hồ sơ chờ kích hoạt.', 409, 'not_activatable')
    now = vn_now()
    row = db.session.execute(select(CustomerAccountActivation).filter_by(makh=customer.makh).with_for_update()).scalar_one_or_none()
    if not row:
        row = CustomerAccountActivation(makh=customer.makh)
        db.session.add(row)
    token = secrets.token_urlsafe(32)
    row.token_hash, row.token_expires_at = _token_hash(token), now + TOKEN_TTL
    row.pending_hoten = row.pending_email = row.pending_password_hash = None
    row.otp_hash = row.otp_expires_at = row.otp_sent_at = None
    row.otp_attempts = row.otp_send_count = 0
    row.completed_at, row.updated_at = None, now
    db.session.commit()
    return dict(activation_token=token, hoten=customer.hoten, sdt=customer.sdt, expires_in=int(TOKEN_TTL.total_seconds()))


def _session(token, *, for_update=True):
    if not isinstance(token, str) or not 20 <= len(token) <= 100:
        raise ActivationError('Phiên kích hoạt không hợp lệ hoặc đã hết hạn. Vui lòng bắt đầu lại.', 401, 'invalid_session')
    query = select(CustomerAccountActivation).filter_by(token_hash=_token_hash(token))
    row = db.session.execute(query.with_for_update() if for_update else query).scalar_one_or_none()
    customer = db.session.get(KhachHang, row.makh) if row else None
    if (not row or row.completed_at or not row.token_expires_at or row.token_expires_at <= vn_now()
            or not customer or customer.trangthai != 'offline'):
        raise ActivationError('Phiên kích hoạt không hợp lệ hoặc đã hết hạn. Vui lòng bắt đầu lại.', 401, 'invalid_session')
    return row, customer


def email_in_use(email, makh=None):
    query = KhachHang.query.filter(func.lower(KhachHang.email) == email.lower())
    if makh is not None:
        query = query.filter(KhachHang.makh != makh)
    return db.session.query(query.exists()).scalar()


def _send_otp(row, customer, now):
    if row.otp_send_count >= OTP_MAX_SENDS:
        raise ActivationError('Bạn đã yêu cầu gửi mã quá nhiều lần. Vui lòng bắt đầu lại sau.', 429, 'otp_send_limit', retry_after=int(TOKEN_TTL.total_seconds()))
    otp = generate_code(6)
    row.otp_hash = generate_password_hash(otp)
    row.otp_expires_at = now + OTP_TTL
    row.otp_attempts = 0
    row.otp_sent_at = now
    row.otp_send_count += 1
    row.token_expires_at = max(row.token_expires_at, now + OTP_TTL)
    row.updated_at = now
    db.session.commit()
    from .email_service import send_email
    name = escape(row.pending_hoten or customer.hoten)
    try:
        send_email(row.pending_email, 'Bin Spa - Mã xác thực kích hoạt tài khoản', f"""
        Xin chào <strong>{name}</strong>,<br><br>
        Bạn đang kích hoạt tài khoản online cho hồ sơ khách hàng tại <strong>Bin Spa</strong>.<br>
        Mã xác thực (OTP) của bạn là:<br><br>
        <h2 style="color: #C9A961; letter-spacing: 2px;">{otp}</h2>
        Mã có hiệu lực trong <strong>{int(OTP_TTL.total_seconds() // 60)} phút</strong>.<br><br>
        Nếu bạn không thực hiện yêu cầu này, vui lòng bỏ qua email.<br><br>
        Trân trọng,<br><strong>Bin Spa</strong>
        """)
    except Exception as error:
        raise ActivationError('Chưa gửi được mã OTP. Vui lòng bấm "Gửi lại mã".', 502, 'otp_send_failed') from error


def submit_details(token, hoten, email, password_hash, sdt=None):
    row, customer = _session(token)
    if sdt is not None and sdt != customer.sdt:
        db.session.rollback()
        raise ActivationError('Không thể thay đổi số điện thoại của hồ sơ khi kích hoạt.', 400, 'phone_locked')
    if email_in_use(email, customer.makh):
        db.session.rollback()
        raise ActivationError('Email đã được sử dụng bởi tài khoản khác.', 409, 'email_taken')
    row.pending_hoten, row.pending_email, row.pending_password_hash = hoten, email, password_hash
    _send_otp(row, customer, vn_now())
    return dict(email=email, otp_expires_in=int(OTP_TTL.total_seconds()))


def resend_otp(token):
    row, customer = _session(token)
    now = vn_now()
    if not row.pending_email:
        db.session.rollback()
        raise ActivationError('Vui lòng hoàn tất thông tin kích hoạt trước.', 400, 'details_required')
    if row.otp_sent_at and now < row.otp_sent_at + OTP_RESEND_COOLDOWN:
        wait = int((row.otp_sent_at + OTP_RESEND_COOLDOWN - now).total_seconds()) + 1
        db.session.rollback()
        raise ActivationError(f'Vui lòng chờ {wait} giây trước khi gửi lại mã.', 429, 'otp_cooldown', retry_after=wait)
    _send_otp(row, customer, now)
    return dict(email=row.pending_email, otp_expires_in=int(OTP_TTL.total_seconds()))


def complete(token, otp):
    """Verify the email OTP and activate the existing record in one transaction."""
    row, customer = _session(token)
    now = vn_now()
    if not row.otp_hash or not row.pending_email or not row.pending_password_hash:
        db.session.rollback()
        raise ActivationError('Vui lòng hoàn tất thông tin kích hoạt trước.', 400, 'details_required')
    if row.otp_attempts >= OTP_MAX_ATTEMPTS:
        db.session.rollback()
        raise ActivationError('Bạn đã nhập sai quá nhiều lần. Vui lòng gửi lại mã mới.', 429, 'otp_locked')
    if not row.otp_expires_at or row.otp_expires_at <= now:
        db.session.rollback()
        raise ActivationError('Mã OTP đã hết hạn. Vui lòng gửi lại mã mới.', 400, 'otp_expired')
    if not check_password_hash(row.otp_hash, otp):
        CustomerAccountActivation.query.filter(CustomerAccountActivation.makh == row.makh,
            CustomerAccountActivation.otp_attempts < OTP_MAX_ATTEMPTS).update(
            {CustomerAccountActivation.otp_attempts: CustomerAccountActivation.otp_attempts + 1}, synchronize_session=False)
        db.session.commit()
        db.session.refresh(row)
        remaining = max(0, OTP_MAX_ATTEMPTS - row.otp_attempts)
        raise ActivationError(f'Mã OTP không đúng. Còn {remaining} lần thử.', 400, 'invalid_otp', remaining=remaining)
    if email_in_use(row.pending_email, customer.makh):
        db.session.rollback()
        raise ActivationError('Email đã được sử dụng bởi tài khoản khác.', 409, 'email_taken')
    values = dict(hoten=row.pending_hoten, email=row.pending_email, password=row.pending_password_hash)
    try:
        # Both compare-and-set updates commit together or not at all. The
        # customer keeps its makh, so bookings, invoices, payments, points
        # and personalisation stay attached to the same record.
        closed = CustomerAccountActivation.query.filter_by(makh=row.makh, token_hash=row.token_hash,
            otp_hash=row.otp_hash, completed_at=None).update({
                CustomerAccountActivation.completed_at: now, CustomerAccountActivation.token_hash: None,
                CustomerAccountActivation.token_expires_at: None, CustomerAccountActivation.otp_hash: None,
                CustomerAccountActivation.otp_expires_at: None, CustomerAccountActivation.pending_password_hash: None,
                CustomerAccountActivation.updated_at: now}, synchronize_session=False)
        activated = KhachHang.query.filter_by(makh=customer.makh, trangthai='offline', sdt=customer.sdt).update({
            KhachHang.hoten: values['hoten'], KhachHang.email: values['email'], KhachHang.matkhau: values['password'],
            KhachHang.trangthai: 'active', KhachHang.auth_version: KhachHang.auth_version + 1,
            KhachHang.otp_code: None, KhachHang.otp_expire: None,
            KhachHang.resettoken: None, KhachHang.resettokenexpire: None}, synchronize_session=False)
        if closed != 1 or activated != 1:
            db.session.rollback()
            raise ActivationError('Hồ sơ đã được kích hoạt hoặc phiên đã thay đổi. Vui lòng đăng nhập hoặc bắt đầu lại.', 409, 'already_completed')
        # Opening the online account counts as a new registration for the
        # welcome programme; the voucher is issued in this same transaction.
        db.session.flush()
        db.session.refresh(customer)
        if not db.session.get(CustomerOtpRegistration, customer.makh):
            db.session.add(CustomerOtpRegistration(makh=customer.makh, registered_at=now))
            db.session.flush()
        from .voucher_issuance_service import issue_welcome
        welcome = issue_welcome(customer, now, opened_from_counter=True)
        db.session.commit()
    except IntegrityError as error:
        db.session.rollback()
        raise ActivationError('Email đã được sử dụng bởi tài khoản khác.', 409, 'email_taken') from error
    except ActivationError:
        raise
    except Exception as error:
        db.session.rollback()
        from .voucher_observability import record
        record('failed', source='welcome', operation='activation', reason='database_or_server_error',
               error_type=type(error).__name__, status=500)
        raise ActivationError('Chưa thể kích hoạt tài khoản. Vui lòng nhập lại OTP.', 500, 'activation_failed') from error
    return dict(makh=customer.makh, sdt=customer.sdt, email=values['email'], welcome_voucher=welcome)
