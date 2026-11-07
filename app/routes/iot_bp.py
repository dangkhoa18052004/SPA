"""API cho thiết bị IoT (đầu đọc RFID ESP32). Xác thực bằng header X-Device-Key, không dùng JWT."""
from flask import Blueprint, current_app, jsonify, request

from ..extensions import db
from ..services import rfid_service
from ..services.rfid_service import DEVICE_ID_RE, RFIDError

iot_bp = Blueprint('iot', __name__, url_prefix='/api/iot')


def _fail(code, message, http_status):
    return jsonify(success=False, status=code, message=message), http_status


def _authenticate(device_id):
    """Ném RFIDError nếu thiếu/sai khóa thiết bị. Không bao giờ ghi log khóa."""
    key = request.headers.get('X-Device-Key')
    if not key:
        rfid_service.require_iot_enabled()
        raise RFIDError('device_unauthorized', 'Thiếu khóa thiết bị', 401)
    if not isinstance(device_id, str) or not DEVICE_ID_RE.match(device_id):
        raise RFIDError('validation_error', 'device_id không hợp lệ', 400)
    rfid_service.authenticate_device(device_id, key)


@iot_bp.route('/ping', methods=['GET'])
def ping():
    """Thiết bị kiểm tra kết nối và khóa khi khởi động."""
    device_id = request.headers.get('X-Device-Id') or request.args.get('device_id')
    try:
        _authenticate(device_id)
    except RFIDError as error:
        return jsonify(error.payload()), error.http_status
    return jsonify(success=True, status='ok', device_id=device_id,
                   server_time=rfid_service.vn_now().isoformat(timespec='seconds')), 200


@iot_bp.route('/checkin', methods=['POST'])
def rfid_checkin():
    data = request.get_json(silent=True)
    device_id = data.get('device_id') if isinstance(data, dict) else None
    try:
        if not isinstance(data, dict):
            if not request.headers.get('X-Device-Key'):
                rfid_service.require_iot_enabled()
                raise RFIDError('device_unauthorized', 'Thiếu khóa thiết bị', 401)
            raise RFIDError('validation_error', 'Body phải là JSON {"uid", "device_id"}', 400)
        _authenticate(device_id)
        http_status, payload = rfid_service.process_scan(data.get('uid'), device_id)
    except RFIDError as error:
        db.session.rollback()
        current_app.logger.info('[rfid] device=%s status=%s', device_id if isinstance(device_id, str) else '-', error.code)
        return jsonify(error.payload()), error.http_status
    except Exception:
        db.session.rollback()
        current_app.logger.error('[rfid] Lỗi xử lý quét thẻ', exc_info=True)
        return _fail('server_error', 'Lỗi hệ thống', 500)
    appointment = payload.get('appointment') or {}
    current_app.logger.info('[rfid] device=%s status=%s customer=%s appointment=%s', device_id, payload['status'],
                            (payload.get('customer') or {}).get('id'), appointment.get('id'))
    return jsonify(payload), http_status
