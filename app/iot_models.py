"""RFID/NFC cards for customer self check-in (ESP32 + RC522) and staff-started card enrollment."""
from .time_utils import vn_now
from datetime import datetime
from .extensions import db


class CustomerRFIDCard(db.Model):
    """One row per card assignment. Old rows are kept (lost/revoked) as card history."""
    __tablename__ = 'customer_rfid_card'
    STATUSES = ('active', 'locked', 'lost', 'revoked')
    # A UID belongs to at most one customer while the card is held (active or temporarily locked).
    HELD_STATUSES = ('active', 'locked')
    __table_args__ = (
        db.CheckConstraint("status IN ('active','locked','lost','revoked')", name='ck_customer_rfid_card_status'),
        db.Index('uq_customer_rfid_card_uid_held', 'uid', unique=True,
                 sqlite_where=db.text("status IN ('active','locked')"),
                 postgresql_where=db.text("status IN ('active','locked')")),
    )
    id = db.Column(db.Integer, primary_key=True)
    makh = db.Column(db.Integer, db.ForeignKey('khachhang.makh'), nullable=False, index=True)
    uid = db.Column(db.String(32), nullable=False, index=True)  # normalized "FB:6E:4E:06"
    status = db.Column(db.String(20), nullable=False, default='active', server_default='active')
    assigned_by = db.Column(db.Integer, db.ForeignKey('nhanvien.manv', ondelete='SET NULL'), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=vn_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=vn_now)
    revoked_at = db.Column(db.DateTime, nullable=True)
    last_used_at = db.Column(db.DateTime, nullable=True)
    customer = db.relationship('KhachHang', lazy=True)


class RFIDEnrollment(db.Model):
    """Staff asks to bind the next scanned card (optionally on one reader) to a customer."""
    __tablename__ = 'rfid_enrollment'
    STATUSES = ('pending', 'completed', 'failed', 'cancelled')
    __table_args__ = (
        db.CheckConstraint("status IN ('pending','completed','failed','cancelled')", name='ck_rfid_enrollment_status'),
        db.Index('ix_rfid_enrollment_status_expires', 'status', 'expires_at'),
    )
    id = db.Column(db.Integer, primary_key=True)
    makh = db.Column(db.Integer, db.ForeignKey('khachhang.makh'), nullable=False, index=True)
    device_id = db.Column(db.String(64), nullable=True)  # NULL = any configured reader
    status = db.Column(db.String(20), nullable=False, default='pending', server_default='pending')
    requested_by = db.Column(db.Integer, db.ForeignKey('nhanvien.manv', ondelete='SET NULL'), nullable=True)
    card_id = db.Column(db.Integer, db.ForeignKey('customer_rfid_card.id', ondelete='SET NULL'), nullable=True)
    uid = db.Column(db.String(32), nullable=True)
    error = db.Column(db.String(40), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=vn_now)
    expires_at = db.Column(db.DateTime, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)
