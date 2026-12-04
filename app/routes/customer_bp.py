from flask import (
    Blueprint,
    current_app,
    redirect,
    jsonify,
    render_template,
    send_from_directory,
    session,
    url_for,
    request,
    abort,
)
from ..ui_assets import portal_assets, customer_public_assets, customer_account_assets
from ..services.spa_information import public_locations

customer_bp = Blueprint('customer', __name__)


@customer_bp.get('/api/customer-language/en')
def customer_english_catalog():
    from ..services.customer_language import english_catalog
    response = jsonify(english_catalog())
    response.headers['Cache-Control'] = 'no-store'
    return response


@customer_bp.app_context_processor
def customer_ui_context():
    # Package pages belong to a separate blueprint but share the customer layout.
    eligible = request.blueprint in ('customer', 'skin') or request.endpoint == 'packages.package_page'
    account = customer_account_assets() if request.endpoint == 'customer.profile' else None
    assets = account if request.endpoint == 'customer.profile' else customer_public_assets() if eligible else None
    from ..time_utils import vn_now
    return {'customer_ui_assets': assets, 'spa_contact_locations': public_locations(),
            'spa_current_year': vn_now().year}

@customer_bp.route('/')
def index():
    return render_template('customer/index.html', spa_locations=public_locations())


@customer_bp.route('/google0835245852bdc722.html')
def google_verification():
    return send_from_directory(
        current_app.static_folder,
        'google0835245852bdc722.html'
    )


@customer_bp.route('/terms')
def terms():
    return render_template('customer/terms.html')


@customer_bp.route('/privacy')
def privacy():
    return render_template('customer/privacy.html')


@customer_bp.route('/services/<int:service_id>')
def service_detail_page(service_id):
    """Trang chi tiết dịch vụ - HTML page"""
    service = None
    from sqlalchemy.exc import SQLAlchemyError
    from ..models import DichVu
    from ..extensions import db
    try:
        service = DichVu.query.filter_by(madv=service_id, active=True).first()
    except SQLAlchemyError:
        db.session.rollback()
    return render_template('customer/service_detail.html', public_service=service)

def _auth_return_path():
    target = request.args.get('redirect', '')
    if target.startswith('/') and not target.startswith(('//', '/auth/')) and '\\' not in target and all(ord(c) >= 32 for c in target):
        return target
    return None


@customer_bp.route('/auth/login')
def login_page():
    target = _auth_return_path()
    return render_template('customer/login.html', auth_return=target)

@customer_bp.route('/auth/register')
def register_page():
    return render_template('customer/register.html', auth_return=_auth_return_path())

@customer_bp.route('/auth/verify-otp')
def verify_otp_page():
    email = session.get('registration_email')  # None: JS lấy từ sessionStorage (otp_email)
    return render_template('customer/verify_otp.html', email=email, auth_return=_auth_return_path())

@customer_bp.route('/auth/activate/verify-otp')
def activation_verify_otp_page():
    # Email/token come from this tab's sessionStorage; nothing is trusted from the URL.
    return render_template('customer/verify_otp.html', email=None, activation=True, auth_return=_auth_return_path())

@customer_bp.route('/auth/forgot-password')
def forgot_password_page():
    return render_template('customer/forgot_password.html')

@customer_bp.route('/auth/reset-password')
def reset_password_page():
    return render_template('customer/reset_password.html')

@customer_bp.route('/appointments/create')
def appointment_create():
    assets = portal_assets('src/booking-main.tsx')
    if not assets:
        abort(503, description='Giao diện đặt lịch đang tạm thời chưa sẵn sàng. Vui lòng thử lại sau.')
    return render_template('customer/booking_react.html', **assets)

@customer_bp.route('/services')
def services():
    return render_template('customer/services.html')

@customer_bp.route('/profile')
def profile():
    return render_template('customer/profile.html')
