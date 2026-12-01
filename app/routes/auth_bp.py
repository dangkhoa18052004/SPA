from ..time_utils import vn_now

from app.services.email_service import send_email
from flask import Blueprint, request, jsonify, current_app, session
from ..extensions import db
from ..models import KhachHang, NhanVien
from ..utils import generate_code

from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest
from ..decorators import login_required
from flask import g
from ..services.auth_validation import json_object, text_field, new_password, email_field, code_field

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _create_customer_access_token_from_session():
    """Issue a new access token when the long-lived Flask session is valid."""
    if session.get('user_type') != 'customer' or not session.get('user_id'):
        return None, "Phiên đăng nhập không tồn tại"

    customer = KhachHang.query.get(session['user_id'])
    from ..services.auth_session_service import version_matches
    if not customer or customer.trangthai != 'active' or not version_matches(customer, session.get('auth_version')):
        session.clear()
        return None, "Tài khoản không tồn tại hoặc đã bị khóa"

    # Touch the permanent session so an active customer stays signed in.
    session.permanent = True
    session.modified = True
    return create_access_token(identity=f"customer:{customer.makh}"), None


@auth_bp.route("/restore-session", methods=["POST"])
def restore_customer_session():
    """Restore an expired/missing JWT from the customer's secure session."""
    access_token, error = _create_customer_access_token_from_session()
    if not access_token:
        return jsonify({
            "success": False,
            "message": error or "Phiên đăng nhập đã hết hạn"
        }), 401

    return jsonify({
        "success": True,
        "access_token": access_token
    }), 200


@auth_bp.route("/profile", methods=["GET"])
@login_required
def get_profile():
    """Lấy thông tin user hiện tại (ĐÃ SỬA LỖI 500)"""
    try:
        identity_str = get_jwt_identity() 
        
        if not identity_str:
            return jsonify({"msg": "Không tìm thấy identity trong token"}), 401

        user = None
        role = None
        name = None
        username = None

        try:
            user_type, user_id_str = identity_str.split(':')
            user_id = int(user_id_str)
        except (ValueError, TypeError):
             return jsonify({"msg": "Định dạng identity không hợp lệ"}), 401

        if user_type == 'staff':
            user = NhanVien.query.get(user_id)
            if user:
                role = user.role
                name = user.hoten
                username = user.taikhoan
        elif user_type == 'customer':
            user = KhachHang.query.get(user_id)
            if user:
                role = 'customer' 
                name = user.hoten
                username = user.taikhoan
        
        if not user:
            return jsonify({"msg": f"Không tìm thấy user {user_type} với ID {user_id}"}), 404
        
        # Trả về thông tin chính xác
        return jsonify({
            "role": role,
            "username": username,
            "name": name
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Lỗi nghiêm trọng trong get_profile: {e}")
        return jsonify({"msg": "Lỗi hệ thống khi lấy thông tin profile"}), 500

@auth_bp.route("/register", methods=["POST"])
def register():
    data = json_object()
    taikhoan = text_field(data, 'taikhoan', 50)
    matkhau = new_password(data.get('matkhau'))
    hoten = text_field(data, 'hoten', 100)
    email = email_field(data)
    sdt = text_field(data, 'sdt', 20)
    if not sdt.isascii() or not sdt.isdecimal() or not 10 <= len(sdt) <= 15:
        return jsonify(success=False, message='Số điện thoại không hợp lệ'), 400
    
    if not all([taikhoan, matkhau, hoten, email, sdt]): 
        return jsonify({"success": False, "message": "Thiếu trường bắt buộc"}), 400
    
    #  Ưu tiên kiểm tra SĐT
    existing_customer_sdt = KhachHang.query.filter_by(sdt=sdt).first()
    
    if existing_customer_sdt:
        
        if existing_customer_sdt.trangthai == 'active':
            return jsonify({
                "success": False, 
                "message": "SĐT này đã được đăng ký. Vui lòng Đăng nhập hoặc dùng chức năng 'Quên mật khẩu'."
            }), 409 
            
        if existing_customer_sdt.trangthai == 'offline':
            return jsonify(success=False, code='activation_required',
                message='Số điện thoại đã có hồ sơ tại Bin Spa. Vui lòng tạo tài khoản từ hồ sơ này.'), 409
        return jsonify(success=False, message='Hồ sơ đã tồn tại. Vui lòng đăng nhập, gửi lại mã tới email đã đăng ký hoặc liên hệ spa để xác minh.'), 409

    if KhachHang.query.filter(
        (KhachHang.taikhoan == taikhoan) | (KhachHang.email == email)
    ).first(): 
        return jsonify({"success": False, "message": "Tên tài khoản hoặc Email đã tồn tại"}), 409

    try:
        otp_code, otp_expire = generate_code(6), vn_now() + timedelta(minutes=10)
        user = KhachHang(
            taikhoan=taikhoan, 
            matkhau=generate_password_hash(matkhau), 
            hoten=hoten, 
            email=email, 
            sdt=sdt, 
            trangthai='pending', 
            otp_code=otp_code, 
            otp_expire=otp_expire
        )
        db.session.add(user)
        db.session.flush()
        from ..models import CustomerOtpRegistration
        db.session.add(CustomerOtpRegistration(makh=user.makh, registered_at=user.ngaytao))
        db.session.commit()

        email_subject = "Bin Spa - Xác nhận đăng ký tài khoản"

        email_body = f"""
        Xin chào <strong>{hoten}</strong>,<br><br>

        Cảm ơn bạn đã đăng ký tài khoản tại <strong>Bin Spa</strong>.<br>
        Để hoàn tất quá trình tạo tài khoản, vui lòng nhập mã xác thực (OTP) dưới đây:<br><br>

        <h2 style="color: #C9A961; letter-spacing: 2px;">{otp_code}</h2>

        Mã OTP này có hiệu lực trong <strong>10 phút</strong> kể từ khi nhận email.<br><br>

        Nếu bạn không thực hiện đăng ký tài khoản, vui lòng bỏ qua email này.<br><br>

        Trân trọng,<br>
        <strong>Bin Spa</strong>
        """

        send_email(email, email_subject, email_body)
        session['registration_email'] = email  # trang nhập OTP hiển thị đúng email vừa đăng ký

        return jsonify({"success": True, "message": "Đăng ký thành công, vui lòng kiểm tra email để xác nhận OTP", "email": email}), 201
        
    except IntegrityError:
        db.session.rollback()
        return jsonify(success=False, message='Tên tài khoản, email hoặc số điện thoại đã tồn tại'), 409
    except Exception:
        db.session.rollback()
        current_app.logger.error('Không thể hoàn tất gửi mã đăng ký; request_id=%s', g.get('request_id'))

        return jsonify({"success": False, "message": "Đăng ký thành công nhưng gửi OTP thất bại"}), 500

PHONE_STATUS_MESSAGES = {
    'new': 'Số điện thoại chưa có hồ sơ. Vui lòng điền thông tin đăng ký.',
    'activation_required': 'Số điện thoại đã có hồ sơ tại Bin Spa. Vui lòng hoàn tất thông tin để tạo tài khoản.',
    'account_exists': 'Số điện thoại đã có tài khoản. Vui lòng đăng nhập hoặc dùng chức năng Quên mật khẩu.',
    'contact_spa': 'Hồ sơ của số điện thoại này đang tạm khóa. Vui lòng liên hệ spa để được hỗ trợ.',
}


def _activation_error(error):
    from ..services.account_activation_service import ActivationError
    db.session.rollback()
    if not isinstance(error, ActivationError):
        raise error
    response = jsonify(success=False, message=error.message, code=error.code,
                       **{k: v for k, v in error.extra.items() if k != 'retry_after'})
    response.status_code = error.status
    if error.extra.get('retry_after'):
        response.headers['Retry-After'] = str(error.extra['retry_after'])
    return response


def _phone(data):
    from ..services.account_activation_service import valid_phone
    sdt = text_field(data, 'sdt', 20)
    if not valid_phone(sdt):
        raise BadRequest('Số điện thoại không hợp lệ')
    return sdt


@auth_bp.route("/register/check-phone", methods=["POST"])
def register_check_phone():
    """Step 1 of sign-up: route the phone to register, activate or login.

    For a counter profile without an account this also opens the activation
    session and returns the stored name for the prefilled form.
    """
    from ..services import account_activation_service as activation
    sdt = _phone(json_object())
    status = activation.phone_status(sdt)
    extra = {}
    if status == 'activation_required':
        try:
            extra = activation.start_session(sdt)
        except Exception as error:
            return _activation_error(error)
    return jsonify(success=True, status=status, message=PHONE_STATUS_MESSAGES[status], **extra), 200


@auth_bp.route("/activation/details", methods=["POST"])
def activation_details():
    from ..services import account_activation_service as activation
    data = json_object()
    token = text_field(data, 'activation_token', 100)
    hoten = text_field(data, 'hoten', 100)
    email = email_field(data)
    password = new_password(data.get('matkhau'))
    if data.get('confirm_matkhau') != password:
        return jsonify(success=False, code='password_mismatch', message='Mật khẩu xác nhận không khớp'), 400
    # The phone is fixed by the verified profile; a different value is refused, never applied.
    sdt = text_field(data, 'sdt', 20) if 'sdt' in data else None
    try:
        result = activation.submit_details(token, hoten, email, generate_password_hash(password), sdt)
        return jsonify(success=True, message='Đã gửi mã OTP tới email của bạn', **result), 200
    except Exception as error:
        return _activation_error(error)


@auth_bp.route("/activation/resend-otp", methods=["POST"])
def activation_resend_otp():
    from ..services import account_activation_service as activation
    token = text_field(json_object(), 'activation_token', 100)
    try:
        return jsonify(success=True, message='Đã gửi lại mã OTP', **activation.resend_otp(token)), 200
    except Exception as error:
        return _activation_error(error)


@auth_bp.route("/activation/verify-otp", methods=["POST"])
def activation_verify_otp():
    from ..services import account_activation_service as activation
    data = json_object()
    token = text_field(data, 'activation_token', 100)
    otp = code_field(data, 'otp_code')
    try:
        result = activation.complete(token, otp)
    except Exception as error:
        return _activation_error(error)
    current_app.logger.info('Counter profile activated online; request_id=%s', g.get('request_id'))
    return jsonify(success=True, message='Kích hoạt tài khoản thành công. Vui lòng đăng nhập.', sdt=result['sdt'],
                   welcome_voucher=result['welcome_voucher']), 200


@auth_bp.route("/verify-otp", methods=["POST"])
def verify_otp():
    data = json_object()
    otp_code = code_field(data, 'otp_code')
    email = email_field(data)
    
    if not otp_code: 
        return jsonify({"success": False, "message": "Thiếu mã OTP"}), 400
    
    # Tìm user có OTP code này
    user = KhachHang.query.filter_by(email=email, otp_code=otp_code).first()
    
    if not user: 
        return jsonify({"success": False, "message": "Mã OTP không hợp lệ"}), 404
    
    if user.trangthai != 'pending': 
        return jsonify({"success": False, "message": "Tài khoản không ở trạng thái chờ kích hoạt"}), 400
    
    if not user.otp_expire or user.otp_expire <= vn_now():
        return jsonify({"success": False, "message": "Mã OTP đã hết hạn"}), 400

    try:
        # Compare-and-set obtains the customer write lock, including on SQLite.
        # A retry/racing request cannot activate or issue a second time.
        changed = KhachHang.query.filter_by(makh=user.makh, trangthai='pending', otp_code=otp_code).filter(
            KhachHang.otp_expire > vn_now()).update(
                {KhachHang.trangthai: 'active', KhachHang.otp_code: None, KhachHang.otp_expire: None},
                synchronize_session=False)
        if not changed:
            db.session.rollback()
            return jsonify(success=False, message='Mã OTP đã được dùng hoặc hết hạn'), 400
        db.session.refresh(user)
        from ..services.voucher_issuance_service import issue_welcome
        welcome = issue_welcome(user)
        db.session.commit()
        return jsonify(success=True, message='Kích hoạt tài khoản thành công', welcome_voucher=welcome), 200
    except Exception as error:
        db.session.rollback()
        from ..services.voucher_observability import record
        record('failed', source='welcome', operation='activation', reason='database_or_server_error', error_type=type(error).__name__, status=500)
        current_app.logger.error('Không thể hoàn tất kích hoạt tài khoản; giao dịch đã rollback')
        return jsonify(success=False, message='Chưa thể kích hoạt tài khoản. Vui lòng thử lại OTP.'), 500

@auth_bp.route("/login/customer", methods=["POST"])
def customer_login():
    data = json_object()
    
    identifier_raw = data.get("taikhoan") or data.get("email") or data.get("sdt")
    matkhau_raw = data.get("matkhau")
    
    identifier = text_field({'identifier': identifier_raw}, 'identifier', 100)
    matkhau = text_field({'password': matkhau_raw}, 'password', 128, strip=False)
    
    if not identifier or not matkhau: 
        return jsonify({"success": False, "message": "Thiếu thông tin đăng nhập"}), 400

    user = KhachHang.query.filter(
        or_(
            KhachHang.taikhoan == identifier, 
            KhachHang.email == identifier, 
            KhachHang.sdt == identifier
        )
    ).first()
    
    if not user or not check_password_hash(user.matkhau, matkhau):
        return jsonify({"success": False, "message": "Tài khoản hoặc mật khẩu không chính xác"}), 401
    if user.sdt and matkhau == user.sdt:
        # Protect legacy counter profiles immediately, even before the approved
        # operator backfill has retired their known default password hashes.
        return jsonify(success=False, message='Mật khẩu mặc định không còn được hỗ trợ. Vui lòng liên hệ spa để xác minh tài khoản.'), 403
    
    if user.trangthai != 'active': 
        return jsonify({"success": False, "message": "Tài khoản chưa được kích hoạt hoặc đã bị khóa"}), 403

    session.clear()  
    session['user_id'] = user.makh
    session['user_type'] = 'customer'
    session['auth_version'] = user.auth_version
    session['user_name'] = user.hoten
    session['avatar'] = user.avatar if hasattr(user, 'avatar') else None
    session.permanent = True  
    
    access_token = create_access_token(identity=f"customer:{user.makh}")
    
    current_app.logger.info('Customer login successful; request_id=%s', g.get('request_id'))
    
    return jsonify({
        "success": True,
        "message": "Đăng nhập thành công",
        "access_token": access_token,
        "redirect_url": "/",
        "user": {
            "makh": user.makh, 
            "taikhoan": user.taikhoan, 
            "hoten": user.hoten
        }
    }), 200

@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    data = json_object()
    
    identifier = text_field(data, 'identifier', 100)
    
    if not identifier: 
        return jsonify({"success": False, "message": "Vui lòng nhập Email hoặc Số điện thoại"}), 400
    
    # Tìm người dùng bằng Email HOẶC SĐT
    user = KhachHang.query.filter(
        or_(
            KhachHang.email == identifier, 
            KhachHang.sdt == identifier
        )
    ).first()
    
    generic_message = 'Nếu tài khoản online đủ điều kiện, mã khôi phục sẽ được gửi tới email đã đăng ký. Hồ sơ tại quầy cần liên hệ spa để xác minh.'
    if not user or not user.email or user.trangthai != 'active':
        return jsonify(success=True, message=generic_message), 200
    if user.sdt and check_password_hash(user.matkhau, user.sdt):
        # Old counter contact email was never proof of account ownership.
        return jsonify(success=True, message=generic_message), 200

    # Nếu họ có email, tiếp tục như cũ
    code = generate_code(6)
    user.resettoken = code
    user.resettokenexpire = vn_now() + timedelta(minutes=15)
    db.session.commit()

    try:
        # Gửi email đến user.email (chứ không phải identifier)
        send_email(user.email, "Đặt lại mật khẩu", f"Mã đặt lại mật khẩu: {code}. Hiệu lực 15 phút.")
        return jsonify(success=True, message=generic_message), 200
    except Exception:
        current_app.logger.error('Không thể gửi mã khôi phục; request_id=%s', g.get('request_id'))
        return jsonify(success=True, message=generic_message), 200
    
@auth_bp.route("/resend-otp", methods=["POST"])
def resend_otp():
    # Lấy user từ session hoặc từ email trong request
    data = json_object()
    email = email_field(data)
    
    if not email:
        return jsonify({"success": False, "message": "Thiếu email"}), 400
    
    user = KhachHang.query.filter_by(email=email, trangthai='pending').first()
    
    if not user:
        return jsonify({"success": False, "message": "Không tìm thấy tài khoản chờ xác thực"}), 404
    
    # Tạo OTP mới
    otp_code = generate_code(6)
    user.otp_code = otp_code
    user.otp_expire = vn_now() + timedelta(minutes=10)
    db.session.commit()
    
    try:
        send_email(email, "Mã OTP mới", f"Mã OTP kích hoạt tài khoản: {otp_code}. Hiệu lực 10 phút.")
        return jsonify({"success": True, "message": "Đã gửi lại mã OTP"}), 200
    except Exception:
        current_app.logger.error('Không thể gửi lại OTP; request_id=%s', g.get('request_id'))
        return jsonify({"success": False, "message": "Gửi OTP thất bại"}), 500

# API CHO NHÂN VIÊN              
@auth_bp.route("/login/staff", methods=["POST"])
def staff_login():
    data = json_object()
    taikhoan = text_field(data, 'taikhoan', 50)
    matkhau = text_field(data, 'matkhau', 128, strip=False)
    
    if not taikhoan or not matkhau: 
        return jsonify({"success": False, "message": "Thiếu tài khoản hoặc mật khẩu"}), 400
    
    staff = NhanVien.query.filter_by(taikhoan=taikhoan).first()
    
    if not staff or not check_password_hash(staff.matkhau, matkhau): 
        return jsonify({"success": False, "message": "Tài khoản hoặc mật khẩu không chính xác"}), 401
    
    if not staff.trangthai: 
        return jsonify({"success": False, "message": "Tài khoản này đã bị vô hiệu hóa"}), 403
    
    session.clear()
    session['user_id'] = staff.manv
    session['user_type'] = 'staff'
    session['auth_version'] = staff.auth_version
    session['user_name'] = staff.hoten
    session['user_role'] = staff.role
    session.permanent = True
    
    access_token = create_access_token(identity=f"staff:{staff.manv}")
    
    return jsonify({
        "success": True,
        "message": "Đăng nhập thành công",
        "access_token": access_token,
        "redirect_url": "/admin/profile",
        "user": {
            "manv": staff.manv, 
            "hoten": staff.hoten, 
            "role": staff.role
        }
    }), 200

@auth_bp.route('/logout', methods=['POST'])
def logout():
    scope = (request.get_json(silent=True) or {}).get('scope')
    if scope not in {'staff', 'customer'} or session.get('user_type') == scope:
        session.clear()
    current_app.logger.info("User logged out, session cleared")
    return jsonify({'success': True, 'message': 'Đăng xuất thành công'})

@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    """Đặt lại mật khẩu bằng mã khôi phục."""
    data = json_object()
    
    reset_code = code_field(data, 'reset_code')
    password = new_password(data.get('matkhau'))
    identifier = text_field({'identifier': data.get('identifier') or data.get('email')}, 'identifier', 100)
    
    if not reset_code or not password:
        return jsonify({"success": False, "message": "Thiếu mã khôi phục hoặc mật khẩu mới"}), 400
    
    user = KhachHang.query.filter(or_(KhachHang.email == identifier, KhachHang.sdt == identifier)).filter_by(
        trangthai='active', resettoken=reset_code).first()
    
    if not user: 
        return jsonify({"success": False, "message": "Mã khôi phục không hợp lệ hoặc đã được sử dụng"}), 400
    if user.sdt and check_password_hash(user.matkhau, user.sdt):
        return jsonify(success=False, message='Hồ sơ cần được xác minh tại spa trước khi kích hoạt online'), 400
        
    if not user.resettokenexpire or user.resettokenexpire <= vn_now():
        return jsonify({"success": False, "message": "Mã khôi phục đã hết hạn"}), 400

    try:
        changed = KhachHang.query.filter_by(makh=user.makh, resettoken=reset_code, trangthai='active', auth_version=user.auth_version).filter(
            KhachHang.resettokenexpire > vn_now()).update({
                KhachHang.matkhau: generate_password_hash(password),
                KhachHang.auth_version: KhachHang.auth_version + 1,
                KhachHang.resettoken: None, KhachHang.resettokenexpire: None}, synchronize_session=False)
        if changed != 1:
            db.session.rollback()
            return jsonify(success=False, message='Mã khôi phục đã được dùng hoặc hết hạn'), 400
        db.session.commit()
        
        return jsonify({"success": True, "message": "Đặt lại mật khẩu thành công"}), 200
        
    except Exception:
        db.session.rollback()
        current_app.logger.error('Không thể đặt lại mật khẩu; request_id=%s', g.get('request_id'))
        return jsonify({"success": False, "message": "Lỗi hệ thống khi cập nhật mật khẩu"}), 500
