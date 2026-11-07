"""Quản lý thẻ RFID của khách (lễ tân/quản lý/admin): xem, gán bằng cách quét, đổi, khóa, báo mất, gỡ."""
from flask import Blueprint, current_app, g, jsonify, request

from ..decorators import roles_required
from ..extensions import db
from ..services import rfid_service
from ..services.rfid_service import RFIDError

rfid_manage_bp = Blueprint('rfid_manage', __name__)
CARD_ROLES = ('admin', 'manager', 'letan')
STATUS_MESSAGES = {'active': 'Đã mở khóa thẻ', 'locked': 'Đã khóa thẻ', 'lost': 'Đã báo mất thẻ', 'revoked': 'Đã gỡ thẻ'}


def _error(error):
    db.session.rollback()
    return jsonify(success=False, msg=error.message, code=error.code), error.http_status


@rfid_manage_bp.route('/rfid/devices', methods=['GET'])
@roles_required(*CARD_ROLES)
def list_devices():
    """Danh sách đầu đọc đã cấu hình (chỉ mã thiết bị, không bao giờ trả khóa)."""
    devices = sorted(rfid_service.device_keys())
    return jsonify(success=True, enabled=bool(devices), devices=devices), 200


@rfid_manage_bp.route('/customers/<int:makh>/rfid-cards', methods=['GET'])
@roles_required(*CARD_ROLES)
def get_customer_cards(makh):
    try:
        return jsonify(success=True, **rfid_service.customer_cards(makh)), 200
    except RFIDError as error:
        return _error(error)


@rfid_manage_bp.route('/customers/<int:makh>/rfid-cards', methods=['POST'])
@roles_required(*CARD_ROLES)
def assign_customer_card(makh):
    """Gán/đổi thẻ bằng UID (dự phòng khi không quét được). Thẻ cũ của khách chuyển sang đã gỡ."""
    data = request.get_json(silent=True) or {}
    try:
        card = rfid_service.assign_card(makh, data.get('uid'), actor_id=g.current_user.manv)
    except RFIDError as error:
        return _error(error)
    current_app.logger.info('[rfid] staff=%s gán thẻ #%s cho khách #%s', g.current_user.manv, card.id, makh)
    return jsonify(success=True, msg='Đã gán thẻ cho khách hàng', card=rfid_service.card_dict(card)), 200


@rfid_manage_bp.route('/customers/<int:makh>/rfid-cards/enroll', methods=['POST'])
@roles_required(*CARD_ROLES)
def start_card_enrollment(makh):
    """Bắt đầu chờ quét: lần quét kế tiếp trên đầu đọc (hoặc bất kỳ đầu đọc) sẽ gán thẻ cho khách."""
    data = request.get_json(silent=True) or {}
    device_id = data.get('device_id') or None
    if device_id is not None and not isinstance(device_id, str):
        return jsonify(success=False, msg='device_id không hợp lệ', code='validation_error'), 400
    try:
        enrollment = rfid_service.start_enrollment(makh, device_id, actor_id=g.current_user.manv)
    except RFIDError as error:
        return _error(error)
    return jsonify(success=True, msg='Mời khách quét thẻ lên đầu đọc',
                   enrollment=rfid_service.enrollment_dict(enrollment)), 201


@rfid_manage_bp.route('/rfid/enrollments/<int:enrollment_id>', methods=['GET'])
@roles_required(*CARD_ROLES)
def get_card_enrollment(enrollment_id):
    try:
        enrollment = rfid_service.get_enrollment(enrollment_id)
    except RFIDError as error:
        return _error(error)
    return jsonify(success=True, enrollment=rfid_service.enrollment_dict(enrollment)), 200


@rfid_manage_bp.route('/rfid/enrollments/<int:enrollment_id>/cancel', methods=['POST'])
@roles_required(*CARD_ROLES)
def cancel_card_enrollment(enrollment_id):
    try:
        enrollment = rfid_service.cancel_enrollment(enrollment_id)
    except RFIDError as error:
        return _error(error)
    return jsonify(success=True, msg='Đã hủy chờ quét thẻ', enrollment=rfid_service.enrollment_dict(enrollment)), 200


@rfid_manage_bp.route('/rfid-cards/<int:card_id>', methods=['PATCH'])
@roles_required(*CARD_ROLES)
def update_card_status(card_id):
    """status: active (mở khóa) | locked (khóa tạm) | lost (báo mất) | revoked (gỡ thẻ)."""
    data = request.get_json(silent=True) or {}
    status = data.get('status')
    try:
        card = rfid_service.set_card_status(card_id, status)
    except RFIDError as error:
        return _error(error)
    current_app.logger.info('[rfid] staff=%s đổi thẻ #%s sang %s', g.current_user.manv, card.id, card.status)
    return jsonify(success=True, msg=STATUS_MESSAGES.get(card.status, 'Đã cập nhật thẻ'),
                   card=rfid_service.card_dict(card)), 200
