from flask import Blueprint, request, jsonify, current_app, g
from ..extensions import db
from ..models import DichVu, DanhMucDichVu
from ..decorators import roles_required 
import base64
import re
import unicodedata
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from ..services.upload_service import read_validated_image, InvalidUploadError
from ..services import commission_service
from ..services.service_pricing import validate_rules

service_manage_bp = Blueprint("service_manage", __name__)


def catalogue_rows(query, lightweight):
    if lightweight:
        return query.with_entities(DichVu, DichVu.anhdichvu.isnot(None)).all()
    from sqlalchemy.orm import undefer
    return [(service, bool(service.anhdichvu)) for service in query.options(undefer(DichVu.anhdichvu)).all()]


def catalogue_photo(service, has_image):
    if not has_image:
        return None
    if service.active:
        # A refreshed admin catalogue must show an image replacement immediately.
        return f'/api/services/{service.madv}/image?width=480&v={g.request_id}'
    # Inactive photos must remain private. Return only a bounded thumbnail inside
    # this authenticated response rather than opening a new public image route.
    from ..services.catalog_images import ThumbnailCache
    from PIL import UnidentifiedImageError, Image
    cache = current_app.extensions.setdefault('service_thumbnails', ThumbnailCache())
    try:
        encoded = cache.render(bytes(service.anhdichvu), 480)
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return None
    return 'data:image/webp;base64,' + base64.b64encode(encoded).decode('ascii')


@service_manage_bp.get('/service-prices')
@roles_required('admin', 'manager', 'letan', 'staff')
def customer_prices():
    from ..models import KhachHang
    from ..services import service_pricing
    from ..services.recommendation_service import serialize_service
    try:
        customer_id = int(request.args.get('makh', ''))
        if not 0 < customer_id <= 2147483647:
            raise ValueError()
    except ValueError:
        return jsonify(msg='Chọn khách hàng để tính giá'), 400
    if g.current_user.role == 'staff':
        from ..models import LichHen
        appointment_id = request.args.get('malh', type=int)
        appointment = db.session.get(LichHen, appointment_id) if appointment_id else None
        from ..services.chat_service import can_book_for_assigned_customer
        assigned_appointment = appointment and appointment.manv == g.current_user.manv and appointment.makh == customer_id
        if not assigned_appointment and not can_book_for_assigned_customer(g.current_user, customer_id):
            return jsonify(msg='Không có quyền xem giá cho khách hàng này'), 403
    customer = db.session.get(KhachHang, customer_id)
    if not customer or customer.trangthai not in ('active', 'offline'):
        return jsonify(msg='Khách hàng không tồn tại hoặc đã ngừng hoạt động'), 404
    ctx = service_pricing.context(customer_id, allow_offline=True)
    lightweight = request.args.get('images') == 'url'
    rows = [dict(serialize_service(s, ctx, include_image=not lightweight),
                 **({'image_url': catalogue_photo(s, has_image)} if lightweight else {}))
            for s, has_image in catalogue_rows(DichVu.query.filter_by(active=True), lightweight)]
    if g.current_user.role == 'staff':
        for row in rows:
            row.pop('discount_label', None)  # The quote need not disclose the customer's rank.
    response = jsonify(services=rows)
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['Vary'] = 'Authorization, Cookie'
    return response


HEALTH_ADVICE_MAX = 2000
HEALTH_ADVICE_ERROR = 'Lời khuyên sức khỏe tối đa 2.000 ký tự'


@service_manage_bp.route('/service-categories', methods=['GET'])
@roles_required('admin', 'manager')
def service_categories():
    query = DanhMucDichVu.query
    if request.args.get('include_hidden') != '1':
        query = query.filter_by(active=True)
    return jsonify(success=True, categories=[dict(id=c.id, name=c.name, slug=c.slug, active=c.active)
        for c in query.order_by(DanhMucDichVu.name).all()])


@service_manage_bp.post('/service-categories')
@service_manage_bp.put('/service-categories/<int:category_id>')
@roles_required('admin', 'manager')
def save_category(category_id=None):
    data = request.get_json(silent=True) or {}
    name = str(data.get('name') or '').strip()
    if not name or len(name) > 100:
        return jsonify(msg='Tên danh mục phải từ 1 đến 100 ký tự'), 400
    raw = unicodedata.normalize('NFKD', name.lower().replace('đ', 'd')).encode('ascii', 'ignore').decode()
    slug = re.sub(r'[^a-z0-9]+', '-', raw).strip('-')[:80]
    if not slug or ('active' in data and not isinstance(data['active'], bool)):
        return jsonify(msg='Tên hoặc trạng thái danh mục không hợp lệ'), 400
    category = db.session.get(DanhMucDichVu, category_id) if category_id else DanhMucDichVu()
    if category is None:
        return jsonify(msg='Không tìm thấy danh mục'), 404
    duplicate = DanhMucDichVu.query.filter((func.lower(DanhMucDichVu.name) == name.lower()) | (DanhMucDichVu.slug == slug))
    if category_id:
        duplicate = duplicate.filter(DanhMucDichVu.id != category_id)
    if duplicate.first():
        return jsonify(msg='Tên danh mục đã tồn tại'), 409
    category.name, category.slug = name, slug
    category.active = data.get('active', category.active if category_id else True)
    db.session.add(category)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(msg='Tên danh mục đã tồn tại'), 409
    return jsonify(id=category.id, name=category.name, slug=category.slug, active=category.active), 200 if category_id else 201


@service_manage_bp.delete('/service-categories/<int:category_id>')
@roles_required('admin', 'manager')
def delete_category(category_id):
    category = DanhMucDichVu.query.filter_by(id=category_id).with_for_update().first()
    if category is None:
        return jsonify(msg='Không tìm thấy danh mục'), 404
    try:
        DichVu.query.filter_by(category_id=category_id).update({'category_id': None}, synchronize_session=False)
        db.session.delete(category)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(msg='Danh mục đang được sử dụng. Vui lòng tải lại và thử lại.'), 409
    return jsonify(success=True, msg='Đã xóa danh mục. Các dịch vụ được giữ ở mục Chưa phân loại.')


def category_value(raw, current_id=None):
    if raw is None or raw == '':
        return None
    if not isinstance(raw, str) or not raw.isdigit() or not 0 < int(raw) <= 2147483647:
        raise ValueError('Danh mục dịch vụ không hợp lệ')
    category = db.session.get(DanhMucDichVu, int(raw))
    if not category or (not category.active and category.id != current_id):
        raise ValueError('Danh mục dịch vụ không tồn tại hoặc đã ngừng hoạt động')
    return category.id

@service_manage_bp.route("/services", methods=["GET"])
@roles_required('admin', 'manager', 'staff', 'letan')
def get_services_admin():
    """Lấy danh sách dịch vụ cho admin (có thể thấy tất cả, kể cả inactive)"""
    try:
        lightweight = request.args.get('images') == 'url'
        services = catalogue_rows(DichVu.query, lightweight)
        can_see_commission = getattr(getattr(g, 'current_user', None), 'role', None) in ('admin', 'manager')
        result = [{
            "madv": s.madv,
            "tendv": s.tendv,
            "gia": str(s.gia),  
            "thoiluong": s.thoiluong,
            "mota": s.mota,
            "post_care_instructions": s.post_care_instructions or "",
            "health_advice": s.health_advice or "",
            "active": s.active,
            "category_id": s.category_id,
            "anhdichvu": base64.b64encode(s.anhdichvu).decode('utf-8') if not lightweight and has_image else None,
            **({'image_url': catalogue_photo(s, has_image)} if lightweight else {}),
            **({
                "discount_rules": s.discount_rules or [],
                "commission_percent": str(s.commission_percent) if s.commission_percent is not None else None,
                "commission_fixed": str(s.commission_fixed) if s.commission_fixed is not None else None,
            } if can_see_commission else {}),
        } for s, has_image in services]
        response = jsonify(result)
        response.headers['Cache-Control'] = 'private, no-store'
        response.headers['Vary'] = 'Authorization, Cookie'
        return response, 200
    except Exception as e:
        current_app.logger.error(f"Lỗi khi lấy DS dịch vụ: {e}")
        return jsonify({"msg": "Lỗi hệ thống"}), 500

@service_manage_bp.route("/services", methods=["POST"])
@roles_required('admin', 'manager') 
def create_service():
    try:
        # Sử dụng request.form thay vì request.get_json() vì có ảnh
        tendv = request.form.get("tendv")
        gia = request.form.get("gia")
        thoiluong = request.form.get("thoiluong")
        mota = request.form.get("mota")
        post_care_instructions = request.form.get("post_care_instructions", "")
        health_advice = request.form.get("health_advice", "").strip()
        anhdichvu = request.files.get("anhdichvu")

        if len(post_care_instructions) > 10000:
            return jsonify({"msg": "Hướng dẫn chăm sóc sau dịch vụ tối đa 10.000 ký tự"}), 400
        if len(health_advice) > HEALTH_ADVICE_MAX:
            return jsonify({"msg": HEALTH_ADVICE_ERROR}), 400
        try:
            commission_percent, commission_fixed = commission_service.parse_policy(
                request.form.get("commission_percent"), request.form.get("commission_fixed"))
        except ValueError as e:
            return jsonify({"msg": str(e)}), 400

        if not tendv or gia is None:
            return jsonify({"msg": "Thiếu tên dịch vụ hoặc giá"}), 400

        new_service = DichVu(
            category_id=category_value(request.form.get('category_id')),
            tendv=tendv, 
            gia=gia, 
            thoiluong=thoiluong, 
            mota=mota, 
            post_care_instructions=post_care_instructions or None,
            health_advice=health_advice or None,
            commission_percent=commission_percent,
            commission_fixed=commission_fixed,
            active=True,
            discount_rules=validate_rules(request.form.get('discount_rules', '[]'))
        )

        # Xử lý ảnh nếu có
        if anhdichvu:
            anhdichvu_data = read_validated_image(anhdichvu)
            new_service.anhdichvu = anhdichvu_data

        db.session.add(new_service)
        db.session.commit()
        return jsonify({"msg": "Thêm dịch vụ thành công", "madv": new_service.madv}), 201
    except ValueError as e:
        db.session.rollback()
        return jsonify(msg=str(e)), 400
    except InvalidUploadError as e:
        db.session.rollback()
        return jsonify(msg=str(e)), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi khi thêm dịch vụ: {e}")
        return jsonify({"msg": "Lỗi hệ thống"}), 500

@service_manage_bp.route("/services/<int:madv>", methods=["PUT"])
@roles_required('admin', 'manager') 
def update_service(madv):
    service = DichVu.query.get(madv)
    if not service:
        return jsonify({"msg": "Không tìm thấy dịch vụ"}), 404

    try:
        if 'discount_rules' in request.form:
            service.discount_rules = validate_rules(request.form['discount_rules'])
        # Sử dụng request.form
        if 'category_id' in request.form:
            service.category_id = category_value(request.form['category_id'], service.category_id)
        if 'tendv' in request.form:
            service.tendv = request.form.get("tendv")
        if 'gia' in request.form:
            service.gia = request.form.get("gia")
        if 'thoiluong' in request.form:
            service.thoiluong = request.form.get("thoiluong")
        if 'mota' in request.form:
            service.mota = request.form.get("mota")
        if 'post_care_instructions' in request.form:
            post_care_instructions = request.form.get("post_care_instructions", "")
            if len(post_care_instructions) > 10000:
                return jsonify({"msg": "Hướng dẫn chăm sóc sau dịch vụ tối đa 10.000 ký tự"}), 400
            service.post_care_instructions = post_care_instructions or None
        if 'health_advice' in request.form:
            health_advice = request.form.get("health_advice", "").strip()
            if len(health_advice) > HEALTH_ADVICE_MAX:
                return jsonify({"msg": HEALTH_ADVICE_ERROR}), 400
            service.health_advice = health_advice or None

        if 'commission_percent' in request.form or 'commission_fixed' in request.form:
            try:
                service.commission_percent, service.commission_fixed = commission_service.parse_policy(
                    request.form.get("commission_percent", service.commission_percent),
                    request.form.get("commission_fixed", service.commission_fixed))
            except ValueError as e:
                return jsonify({"msg": str(e)}), 400

        if 'active' in request.form:
            active_value = request.form.get("active")
            service.active = active_value.lower() == 'true'

        # Xử lý ảnh nếu có
        anhdichvu = request.files.get("anhdichvu")
        if anhdichvu:
            anhdichvu_data = read_validated_image(anhdichvu)
            service.anhdichvu = anhdichvu_data

        db.session.commit()
        return jsonify({"msg": "Cập nhật dịch vụ thành công"}), 200
    except ValueError as e:
        db.session.rollback()
        return jsonify(msg=str(e)), 400
    except InvalidUploadError as e:
        db.session.rollback()
        return jsonify(msg=str(e)), 400
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi khi cập nhật dịch vụ: {e}")
        return jsonify({"msg": "Lỗi hệ thống"}), 500

@service_manage_bp.route("/services/<int:madv>", methods=["DELETE"])
@roles_required('admin', 'manager')
def delete_service(madv):
    """Keep legacy deactivation; permanently remove unused entries on request."""
    service = DichVu.query.filter_by(madv=madv).with_for_update().first()
    if not service:
        return jsonify({"msg": "Không tìm thấy dịch vụ"}), 404

    if request.args.get('permanent') == '1':
        from ..services.catalog_deletion import delete_unused_entry, CatalogEntryInUse
        try:
            delete_unused_entry(service)
        except CatalogEntryInUse:
            db.session.rollback()
            return jsonify(msg='Không thể xóa dịch vụ đang được sử dụng trong lịch hẹn, hóa đơn, gói hoặc dữ liệu liên quan. Bạn có thể sửa và ngừng hoạt động dịch vụ.'), 409
        return jsonify(success=True, msg='Đã xóa dịch vụ')

    try:
        service.active = False
        db.session.commit()
        return jsonify({"success": True, "msg": "Xóa dịch vụ thành công"}), 200
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi khi xóa dịch vụ {madv}: {e}", exc_info=True)
        return jsonify({"msg": "Lỗi hệ thống khi xóa dịch vụ"}), 500
