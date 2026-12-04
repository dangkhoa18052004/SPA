import os
from flask_cors import CORS
from flask import Flask, jsonify, request, g, render_template
from uuid import uuid4
from werkzeug.exceptions import HTTPException, NotFound, RequestEntityTooLarge
from .config import Config, validate_production_config, database_engine_options
from .extensions import db, migrate, jwt, mail

def create_app(config_overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)
    validate_production_config(app.config)
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = database_engine_options(
        app.config.get('SQLALCHEMY_DATABASE_URI'), app.config.get('SQLALCHEMY_ENGINE_OPTIONS'))
    hops = app.config.get('TRUSTED_PROXY_HOPS', 0)
    if type(hops) is not int or not 0 <= hops <= 2:
        raise RuntimeError('TRUSTED_PROXY_HOPS phải từ 0 đến 2, theo số proxy tin cậy thực tế.')
    if hops:
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops, x_host=0, x_port=0, x_prefix=0)
    if app.config.get('APP_ENV') == 'production' or str(app.config.get('RENDER') or '').lower() == 'true':
        app.config['SESSION_COOKIE_SECURE'] = True
    app.config['MAIL_DEFAULT_SENDER'] = ('Bin Spa', app.config.get('MAIL_FROM'))
    CORS(app, supports_credentials=True, origins=['http://127.0.0.1:5000', 'http://localhost:5000', 'https://binspa.id.vn'])
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    mail.init_app(app)
    from .services.auth_session_service import version_matches, valid_cookie_user

    @jwt.additional_claims_loader
    def account_version_claim(identity):
        from .decorators import resolve_active_identity
        user, _kind = resolve_active_identity(identity)
        return {'auth_version': user.auth_version} if user else {}

    @app.before_request
    def assign_request_id():
        g.request_id = uuid4().hex
        from flask import session
        if request.endpoint != 'static' and not request.path.startswith('/static/') and session.get('user_type') and not valid_cookie_user()[0]:
            session.clear()
        if (request.path == '/api' or request.path.startswith('/api/')) and request.blueprint != 'iot' and request.is_json and request.get_data(cache=True):
            if not isinstance(request.get_json(), dict):
                return jsonify(success=False, message='JSON phải là một object'), 400

    @jwt.user_lookup_loader
    def load_active_jwt_user(_header, _claims):
        # Runs for every @jwt_required, including routes with their own helpers.
        from .decorators import resolve_active_identity
        user, user_type = resolve_active_identity(_claims.get('sub'))
        if not version_matches(user, _claims.get('auth_version')):
            return None
        g.current_user, g.current_user_type = user, user_type
        return user

    @jwt.user_lookup_error_loader
    def inactive_jwt_user(_header, _claims):
        from .decorators import resolve_active_identity
        user, kind = resolve_active_identity(_claims.get('sub'), require_active=False)
        inactive = user and (not user.trangthai if kind == 'staff' else user.trangthai != 'active')
        return jsonify(success=False, code='session_expired', message='Phiên đăng nhập không hợp lệ hoặc tài khoản không hoạt động'), 403 if inactive else 401

    @jwt.invalid_token_loader
    def invalid_jwt(_reason):
        return jsonify(success=False, code='session_expired', message='Token không hợp lệ'), 401

    @jwt.expired_token_loader
    def expired_jwt(_header, _claims):
        return jsonify(success=False, code='session_expired', message='Phiên đăng nhập đã hết hạn'), 401

    @jwt.unauthorized_loader
    def missing_jwt(_reason):
        return jsonify(success=False, code='session_expired', message='Vui lòng đăng nhập'), 401

    from .services.runtime_service import register_runtime
    register_runtime(app)

    @app.after_request
    def operations_response_headers(response):
        response.headers['X-Request-ID'] = g.get('request_id', uuid4().hex)
        if (request.path == '/api' or request.path.startswith('/api/')) and response.status_code >= 400 and response.is_json:
            payload = response.get_json()
            if isinstance(payload, dict):
                payload.setdefault('success', False)
                payload.setdefault('message', payload.get('msg', 'Yêu cầu không thành công'))
                payload.setdefault('code', f'http_{response.status_code}')
                payload.setdefault('request_id', g.get('request_id'))
                response.set_data(app.json.dumps(payload))
        if request.blueprint == 'operations':
            response.headers['Cache-Control'] = 'no-store'
            response.headers['X-Content-Type-Options'] = 'nosniff'
            response.headers['Referrer-Policy'] = 'same-origin'
            response.headers['Permissions-Policy'] = 'geolocation=(self)'
        return response

    @app.errorhandler(NotFound)
    def handle_page_not_found(error):
        if request.path == '/api' or request.path.startswith('/api/'):
            return handle_http_error(error)
        # Pages get a Vietnamese 404 with ways back; APIs, assets and health checks keep their responses.
        if request.path.startswith(('/api/', '/static/', '/health', '/__qa/')) or not request.accept_mimetypes.accept_html:
            return error
        message = error.description if error.description != NotFound.description else None
        return render_template('customer/not_found.html', message=message), 404

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_error):
        return jsonify({
            "success": False,
            "message": "Tệp tải lên vượt quá dung lượng cho phép"
        }), 413

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        if request.path != '/api' and not request.path.startswith('/api/'):
            return error
        response = error.get_response()
        response.data = app.json.dumps(dict(success=False, code=f'http_{error.code}',
            message=error.description if error.code < 500 else error.name, request_id=g.get('request_id')))
        response.content_type = 'application/json'
        return response

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        db.session.rollback()
        # Never log request bodies, provider messages or credentials here.
        app.logger.error('Unhandled %s; request_id=%s', type(error).__name__, g.get('request_id'))
        if request.path == '/api' or request.path.startswith('/api/'):
            return jsonify(success=False, message='Lỗi hệ thống. Vui lòng thử lại sau.'), 500
        from werkzeug.exceptions import InternalServerError
        return InternalServerError()

    from .routes.dashboard_api_bp import dashboard_api_bp
    from .routes.auth_bp import auth_bp
    from .routes.profile_bp import profile_bp
    from .routes.chat_bp import chat_bp
    from .routes.service_bp import service_bp
    from .routes.payment_bp import payment_bp
    from .routes.appointment_bp import appointment_bp
    from .routes.customer_bp import customer_bp
    from .routes.staff_bp import staff_bp
    from .routes.analytics_bp import analytics_bp
    from .routes.review_bp import review_bp

    app.register_blueprint(dashboard_api_bp, url_prefix='/api/dashboard')
    app.register_blueprint(customer_bp, url_prefix='/')
    from .routes.ui_preview_bp import ui_preview_bp
    app.register_blueprint(ui_preview_bp)
    from .routes.ui_staff_preview_bp import ui_staff_preview_bp
    app.register_blueprint(ui_staff_preview_bp)
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(profile_bp, url_prefix="/api/profile")
    app.register_blueprint(chat_bp, url_prefix="/api/chat")
    app.register_blueprint(service_bp, url_prefix="/api/services")
    app.register_blueprint(payment_bp, url_prefix="/api/payment")
    app.register_blueprint(appointment_bp, url_prefix="/api/appointments")
    app.register_blueprint(staff_bp, url_prefix="/api")
    app.register_blueprint(analytics_bp, url_prefix="/api/analytics")
    app.register_blueprint(review_bp, url_prefix="/api/reviews")
    from .routes.package_bp import package_bp
    from .services.notification_service import register_commands
    app.register_blueprint(package_bp)
    from .routes.loyalty_bp import loyalty_bp
    from .admin.loyalty_manage_bp import admin_loyalty_bp
    app.register_blueprint(loyalty_bp)
    app.register_blueprint(admin_loyalty_bp)
    from .routes.ai_bp import ai_bp
    app.register_blueprint(ai_bp)
    from .routes.recommendation_bp import recommendation_bp
    app.register_blueprint(recommendation_bp)
    from .routes.crm_bp import crm_bp
    app.register_blueprint(crm_bp)
    from .routes.skin_bp import skin_bp
    app.register_blueprint(skin_bp)
    from .routes.release_bp import release_bp
    app.register_blueprint(release_bp)
    from .routes.operations_bp import operations_bp, register_commands as register_operations_commands
    app.register_blueprint(operations_bp)
    register_operations_commands(app)
    from .routes.iot_bp import iot_bp
    app.register_blueprint(iot_bp)
    register_commands(app)
    from .services.legacy_account_service import register_commands as register_legacy_account_commands
    register_legacy_account_commands(app)

    # Đăng ký blueprints admin
    from .admin.staff_manage_bp import staff_manage_bp
    from .admin.service_manage_bp import service_manage_bp
    from .admin.shift_manage_bp import shift_manage_bp
    from .admin.role_manage_bp import role_manage_bp
    from .admin.salary_manage_bp import salary_manage_bp
    from .admin.invoice_manage_bp import invoice_manage_bp
    from .admin.chat_manage_bp import chat_manage_bp
    from .admin.appointment_manage_bp import appointment_manage_bp
    from .admin.admin_bp import admin_bp
    from .admin.rfid_manage_bp import rfid_manage_bp
    
    app.register_blueprint(admin_bp, url_prefix="/admin")    
    app.register_blueprint(staff_manage_bp, url_prefix="/api/admin")
    app.register_blueprint(service_manage_bp, url_prefix="/api/admin")
    app.register_blueprint(shift_manage_bp, url_prefix="/api/admin")
    app.register_blueprint(role_manage_bp, url_prefix="/api/admin")
    app.register_blueprint(salary_manage_bp, url_prefix="/api/admin")
    app.register_blueprint(invoice_manage_bp, url_prefix="/api/admin")
    app.register_blueprint(appointment_manage_bp, url_prefix="/api/admin")
    app.register_blueprint(chat_manage_bp, url_prefix="/api/admin")
    app.register_blueprint(rfid_manage_bp, url_prefix="/api/admin")

    # Thêm alias cho GET /api/admin/reviews/stats
    from .decorators import roles_required
    @app.route("/api/admin/reviews/stats", methods=["GET"])
    @roles_required('admin', 'manager')
    def admin_review_stats_alias():
        from .services.review_service import get_admin_review_stats
        return jsonify(get_admin_review_stats()), 200

    return app
