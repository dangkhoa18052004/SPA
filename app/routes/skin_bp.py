"""Customer skin (acne) analysis: page /skin-analysis and /api/me/skin-analyses (flag SKIN_ANALYSIS_ENABLED)."""
import io

from flask import Blueprint, abort, current_app, g, jsonify, render_template, request, send_file

from ..decorators import customer_required, roles_required
from ..models import KhachHang, NhanVien
from ..services import skin_analysis_service as skin
from ..services import skin_recommendation_service as recommender

skin_bp = Blueprint('skin', __name__)


@skin_bp.before_request
def enabled():
    if not current_app.config.get('SKIN_ANALYSIS_ENABLED'):
        abort(404)


@skin_bp.after_request
def private(response):
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['Vary'] = 'Authorization, Cookie'
    return response


@skin_bp.errorhandler(skin.SkinAnalysisError)
def failed(error):
    return jsonify(success=False, message=error.message), error.status_code


def active_customer():
    if g.current_user.trangthai != 'active':
        raise skin.SkinAnalysisError('Tài khoản chưa được kích hoạt.', 403)
    return g.current_user


@skin_bp.get('/skin-analysis')
def page():
    return render_template('customer/skin_analysis.html', consent_version=skin.CONSENT_VERSION,
                           analysis_id=None,
                           recommendations_enabled=bool(current_app.config.get('SKIN_RECOMMENDATIONS_ENABLED')),
                           recommendation_consent_version=recommender.CONSENT_VERSION)


@skin_bp.get('/skin-analysis/<int:analysis_id>')
def detail_page(analysis_id):
    return render_template('customer/skin_analysis.html', consent_version=skin.CONSENT_VERSION,
                           analysis_id=analysis_id, recommendations_enabled=bool(current_app.config.get('SKIN_RECOMMENDATIONS_ENABLED')))


@skin_bp.post('/api/me/skin-analyses')
@customer_required
def create():
    customer = active_customer()
    f = request.files.get('image')
    consent = request.form.get('consent') == skin.CONSENT_VERSION
    angle = request.form.get('angle')
    batch_id = request.form.get('batch_id')
    return jsonify(success=True, data=skin.analyze(customer.makh, f.read() if f else b'', consent, angle=angle, batch_id=batch_id))


@skin_bp.get('/api/me/skin-analyses')
@customer_required
def list_analyses():
    return jsonify(success=True, data=skin.history(active_customer().makh))


@skin_bp.get('/api/me/skin-analyses/<int:analysis_id>')
@customer_required
def detail(analysis_id):
    return jsonify(success=True, data=skin.serialize(skin.owned(active_customer().makh, analysis_id)))


@skin_bp.get('/api/me/skin-analyses/<int:analysis_id>/image')
@customer_required
def image(analysis_id):
    with open(skin.image_path(active_customer().makh, analysis_id), 'rb') as f:
        return send_file(io.BytesIO(f.read()), mimetype='image/jpeg', max_age=0)


@skin_bp.post('/api/me/skin-analyses/<int:analysis_id>/recommendations')
@customer_required
def recommendations(analysis_id):
    if not current_app.config.get('SKIN_RECOMMENDATIONS_ENABLED'):
        abort(404)
    return jsonify(success=True, data=recommender.recommend(active_customer().makh, analysis_id))


@skin_bp.post('/api/me/skin-analyses/<int:analysis_id>/lesions/<int:lesion_id>/skinive')
@customer_required
def skinive(analysis_id, lesion_id):
    """Skinive second opinion for one stored lesion; body {"consent": SKINIVE_CONSENT_VERSION}."""
    body = request.get_json(silent=True) or {}
    consent = body.get('consent') == skin.SKINIVE_CONSENT_VERSION
    return jsonify(success=True, data=skin.skinive_opinion(active_customer().makh, analysis_id, lesion_id, consent))


@skin_bp.delete('/api/me/skin-analyses/<int:analysis_id>')
@customer_required
def remove(analysis_id):
    skin.delete(active_customer().makh, analysis_id)
    return jsonify(success=True)


# --- Staff APIs: Quản lý xem ảnh và hồ sơ soi da của khách hàng ---

@skin_bp.get('/api/admin/customers/<int:makh>/skin-analyses')
@roles_required('admin', 'manager', 'letan', 'staff')
def admin_customer_skin_analyses(makh):
    customer = KhachHang.query.get(makh)
    if not customer:
        abort(404, description="Khách hàng không tồn tại")
    return jsonify(success=True, data=skin.history(makh))


@skin_bp.get('/api/admin/customers/<int:makh>/skin-analyses/<int:analysis_id>')
@roles_required('admin', 'manager', 'letan', 'staff')
def admin_customer_skin_detail(makh, analysis_id):
    customer = KhachHang.query.get(makh)
    if not customer:
        abort(404, description="Khách hàng không tồn tại")
    return jsonify(success=True, data=skin.serialize(skin.owned(makh, analysis_id)))


@skin_bp.get('/api/admin/customers/<int:makh>/skin-analyses/<int:analysis_id>/image')
def admin_customer_skin_image(makh, analysis_id):
    customer = KhachHang.query.get(makh)
    if not customer:
        abort(404, description="Khách hàng không tồn tại")
    
    # Check access: allow Bearer token, ?token= param, or session
    user = None
    token = request.args.get('token')
    if token:
        try:
            from flask_jwt_extended import decode_token
            decoded = decode_token(token)
            identity = decoded.get('sub')
            if identity and identity.startswith('staff:'):
                staff_id = int(identity.split(':', 1)[1])
                user = NhanVien.query.get(staff_id)
        except Exception as e:
            current_app.logger.warning('Failed to decode staff image token: %s', e)
            user = None

    if not user:
        try:
            from flask_jwt_extended import verify_jwt_in_request
            verify_jwt_in_request()
            from ..decorators import get_current_user
            u, utype = get_current_user()
            if utype == 'staff':
                user = u
        except Exception:
            pass

    if not user or user.role not in ('admin', 'manager', 'letan', 'staff'):
        abort(403)

    path = skin.image_path(makh, analysis_id)
    with open(path, 'rb') as f:
        return send_file(io.BytesIO(f.read()), mimetype='image/jpeg', max_age=0)
