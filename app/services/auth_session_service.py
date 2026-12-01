"""Account-wide revocation shared by JWTs, signed cookies and all web workers."""
from flask import session
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

from ..models import KhachHang, NhanVien


@event.listens_for(Session, 'before_flush')
def revoke_changed_credentials(db_session, _flush_context, _instances):
    # ORM writes in admin/profile/backfill share the same rule. Bulk UPDATEs
    # (OTP/reset compare-and-set) must increment explicitly in their statement.
    for user in db_session.dirty:
        if isinstance(user, (KhachHang, NhanVien)):
            state = inspect(user)
            # Roles are read from the database on each request. Changing a role
            # does not require logging out; password/status changes do.
            fields = ['matkhau', 'trangthai']
            security_changed = any(state.attrs[name].history.has_changes() for name in fields)
            if security_changed:
                user.auth_version = type(user).auth_version + 1
            if isinstance(user, KhachHang) and (security_changed or any(
                    state.attrs[name].history.has_changes() for name in ('email', 'sdt', 'taikhoan'))):
                # Old recovery/activation codes must not outlive credential,
                # status or recovery-contact changes made through another flow.
                user.resettoken = user.resettokenexpire = user.otp_code = user.otp_expire = None


def version_matches(user, version):
    return user is not None and type(version) is int and version == user.auth_version


def valid_cookie_user():
    # Cookies issued before auth_version was introduced are already revoked.
    # Reject them before querying models that require the upgraded schema.
    version = session.get('auth_version')
    if type(version) is not int or version < 1:
        return None, None
    from ..decorators import resolve_active_identity
    user, kind = resolve_active_identity(f"{session.get('user_type')}:{session.get('user_id')}")
    if not version_matches(user, version):
        return None, None
    return user, kind


def bind_session_version():
    """Bind a newly authenticated session; callers must already verify credentials."""
    from ..decorators import resolve_active_identity
    user, _kind = resolve_active_identity(f"{session.get('user_type')}:{session.get('user_id')}")
    if user:
        session['auth_version'] = user.auth_version
