from flask import Blueprint, request, jsonify, current_app, g
from ..extensions import db
from ..models import DichVu, DanhMucDichVu
from ..decorators import roles_required 
import base64
from ..services.upload_service import read_validated_image, InvalidUploadError
from ..services import commission_service
from ..services.service_pricing import validate_rules

service_manage_bp = Blueprint("service_manage", __name__)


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
        if not appointment or appointment.manv != g.current_user.manv or appointment.makh != customer_id:
            return jsonify(msg='Không có quyền xem giá cho khách hàng này'), 403
    customer = db.session.get(KhachHang, customer_id)
    if not customer or customer.trangthai != 'active':
        return jsonify(msg='Khách hàng không tồn tại hoặc đã ngừng hoạt động'), 404
    ctx = service_pricing.context(customer_id)
    rows = [serialize_service(s, ctx) for s in DichVu.query.filter_by(active=True).all()]
    if g.current_user.role == 'staff':
        for row in rows:
            row.pop('discount_label', None)  # The quote need not disclose the customer's rank.
    response = jsonify(services=rows)
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['Vary'] = 'Authorization, Cookie'
    return response


@service_manage_bp.route('/service-categories', methods=['GET'])
@roles_required('admin', 'manager')
def service_categories():
    return jsonify(success=True, categories=[dict(id=c.id, name=c.name, slug=c.slug)
        for c in DanhMucDichVu.query.filter_by(active=True).order_by(DanhMucDichVu.name).all()])


def category_value(raw):
    if raw is None or raw == '':
        return None
    if not isinstance(raw, str) or not raw.isdigit() or not 0 < int(raw) <= 2147483647:
        raise ValueError('Danh mục dịch vụ không hợp lệ')
    category = db.session.get(DanhMucDichVu, int(raw))
    if not category or not category.active:
        raise ValueError('Danh mục dịch vụ không tồn tại hoặc đã ngừng hoạt động')
    return category.id

@service_manage_bp.route("/services", methods=["GET"])
@roles_required('admin', 'manager', 'staff', 'letan')
def get_services_admin():
    """Lấy danh sách dịch vụ cho admin (có thể thấy tất cả, kể cả inactive)"""
    try:
        services = DichVu.query.all()
        can_see_commission = getattr(getattr(g, 'current_user', None), 'role', None) in ('admin', 'manager')
        result = [{
            "madv": s.madv,
            "tendv": s.tendv,
            "gia": str(s.gia),  
            "thoiluong": s.thoiluong,
            "mota": s.mota,
            "post_care_instructions": s.post_care_instructions or "",
            "active": s.active,
            "category_id": s.category_id,
            "anhdichvu": base64.b64encode(s.anhdichvu).decode('utf-8') if s.anhdichvu else None,
            **({
                "discount_rules": s.discount_rules or [],
                "commission_percent": str(s.commission_percent) if s.commission_percent is not None else None,
                "commission_fixed": str(s.commission_fixed) if s.commission_fixed is not None else None,
            } if can_see_commission else {}),
        } for s in services]
        return jsonify(result), 200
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
        anhdichvu = request.files.get("anhdichvu")

        if len(post_care_instructions) > 10000:
            return jsonify({"msg": "Hướng dẫn chăm sóc sau dịch vụ tối đa 10.000 ký tự"}), 400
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
            service.category_id = category_value(request.form['category_id'])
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
    """Soft-delete dịch vụ bằng cách chuyển active = False."""
    service = DichVu.query.get(madv)
    if not service:
        return jsonify({"msg": "Không tìm thấy dịch vụ"}), 404

    try:
        service.active = False
        db.session.commit()
        return jsonify({"success": True, "msg": "Xóa dịch vụ thành công"}), 200
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Lỗi khi xóa dịch vụ {madv}: {e}", exc_info=True)
        return jsonify({"msg": "Lỗi hệ thống khi xóa dịch vụ"}), 500
