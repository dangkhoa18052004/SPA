"""Read-only view of service invoices and package sale receipts."""
import json
from functools import lru_cache
import sys
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy import select, union_all, literal, cast, String, func, case
from ..extensions import db
from ..models import HoaDon, GoiDichVuPurchase, ChiTietHoaDon, KhachHang
from ..time_utils import VIETNAM_TZ, to_vietnam
from . import loyalty_service as loyalty

LOCAL_TZ = VIETNAM_TZ


@lru_cache(maxsize=1)
def _casefold_mapping():
    """Python's Unicode casefold, independent of PostgreSQL database locale."""
    source, destination, expansions = [], [], []
    for index in range(sys.maxunicode + 1):
        character = chr(index)
        folded = character.casefold()
        if character == folded:
            continue
        if len(folded) == 1:
            source.append(character)
            destination.append(folded)
        else:
            expansions.append((character, folded))
    return ''.join(source), ''.join(destination), expansions


def casefold_search(expression, search):
    if db.engine.dialect.name == 'sqlite':
        connection = db.session.connection().connection.driver_connection
        connection.create_function('binspa_casefold', 1, lambda value: str(value or '').casefold(), deterministic=True)
        return func.binspa_casefold(expression)
    source, destination, expansions = _casefold_mapping()
    # Expansions disjoint from the query cannot contribute to a substring
    # match. This keeps ordinary Vietnamese/ASCII searches short while also
    # preserving cases such as STRAẞE -> strasse from the original contract.
    characters = set(search)
    for original, folded in expansions:
        if characters.intersection(folded):
            expression = func.replace(expression, original, folded)
    return func.translate(expression, source, destination)


def timestamp(value, local=True):
    converted = to_vietnam(value, source=LOCAL_TZ)
    return converted.isoformat() if converted else None


def service_query():
    return HoaDon.query.options(joinedload(HoaDon.khachhang), joinedload(HoaDon.nhanvien),
                                selectinload(HoaDon.thanhtoan),
                                selectinload(HoaDon.chitiet).joinedload(ChiTietHoaDon.dichvu))


def package_query():
    return GoiDichVuPurchase.query.options(joinedload(GoiDichVuPurchase.customer),
                                          joinedload(GoiDichVuPurchase.creator),
                                          joinedload(GoiDichVuPurchase.confirmer))


def serialize_service(invoice, context=None):
    from . import branch_scope
    payments = sorted(invoice.thanhtoan, key=lambda payment: payment.matt)
    payment = payments[-1] if payments else None
    cash_received = None
    if payment and payment.phuongthuc == 'Tiền mặt':
        try:
            metadata = json.loads(payment.ghichu or '{}')
            cash_received = metadata.get('cash_received') if isinstance(metadata, dict) else None
            if cash_received is not None:
                received = Decimal(str(cash_received))
                cash_received = str(received) if received.is_finite() and received >= loyalty.payable(invoice) else None
        except (ValueError, TypeError, InvalidOperation):
            cash_received = None  # Historical notes may be free text or unrelated JSON.
    return dict(**branch_scope.info(invoice.branch_id), transaction_type='service', display_type_label='Dịch vụ riêng lẻ', **loyalty.payment_summary(invoice, context),
                id=invoice.mahd, code=f'HD{invoice.mahd:06d}',
                customer_name=invoice.khachhang.hoten if invoice.khachhang else 'N/A',
                customer_phone=invoice.khachhang.sdt if invoice.khachhang else None,
                appointment_id=invoice.malh, package_name=None,
                total_amount=str(invoice.tongtien), status=invoice.trangthai,
                payment_method=payment.phuongthuc if payment else None,
                created_at=timestamp(invoice.ngaylap),
                paid_at=timestamp(payment.ngaythanhtoan) if payment else None,
                staff_name=invoice.nhanvien.hoten if invoice.nhanvien else None,
                source_label=invoice.nhanvien.hoten if invoice.nhanvien else 'Không có thông tin',
                cash_received=cash_received,
                change=str(Decimal(cash_received) - loyalty.payable(invoice)) if cash_received is not None else None,
                payment_reference=f'HD{invoice.mahd}', can_pay=invoice.trangthai == 'Chưa thanh toán',
                detail_url=f'/api/admin/billing/transactions/service/{invoice.mahd}',
                items=[dict(name=item.dichvu.tendv if item.dichvu else 'Dịch vụ không xác định',
                            quantity=item.soluong, unit_price=str(item.dongia), total=str(item.thanhtien),
                            regular_price=(item.price_snapshot or {}).get('regular_price'),
                            discount_percent=(item.price_snapshot or {}).get('discount_percent'))
                       for item in invoice.chitiet])


def serialize_package(purchase, context=None):
    from . import branch_scope
    snapshot = purchase.snapshot_json or {}
    staff = purchase.confirmer or purchase.creator
    return dict(**branch_scope.package_sale_info(purchase), transaction_type='package', display_type_label='Gói dịch vụ', id=purchase.id, **loyalty.payment_summary(purchase, context),
                code=f'PG{purchase.id:06d}', customer_name=purchase.customer.hoten if purchase.customer else 'N/A',
                customer_phone=purchase.customer.sdt if purchase.customer else None,
                appointment_id=None, package_name=snapshot.get('tengoi', 'Gói dịch vụ'),
                total_amount=str(purchase.amount),
                status={'paid': 'Đã thanh toán', 'pending': 'Chưa thanh toán',
                        'failed': 'Thất bại', 'cancelled': 'Đã hủy'}.get(purchase.status, purchase.status),
                payment_method={'cash': 'Tiền mặt', 'vietqr': 'VietQR', 'points': 'Điểm thưởng'}.get(purchase.payment_method, purchase.payment_method),
                created_at=timestamp(purchase.created_at, local=True), paid_at=timestamp(purchase.paid_at, local=True),
                staff_name=staff.hoten if staff else None, source_label=staff.hoten if staff else 'Khách mua online',
                cash_received=str(purchase.cash_received) if purchase.cash_received is not None else None,
                change=str(purchase.cash_received - loyalty.payable(purchase)) if purchase.cash_received is not None else None,
                payment_reference=f'PKG{purchase.id}', validity_months=snapshot.get('validity_months'),
                can_pay=purchase.status == 'pending',
                detail_url=f'/api/admin/billing/transactions/package/{purchase.id}',
                items=[dict(name=item.get('tendv', 'Dịch vụ'), sessions=item.get('total_sessions', 0))
                       for item in snapshot.get('items', [])])


def pagination(filters, total=None):
    try:
        page, size = int(filters.get('page', 1)), int(filters.get('page_size', 20))
    except (ValueError, TypeError):
        raise ValueError('Phân trang không hợp lệ')
    if page < 1 or not 1 <= size <= 100:
        raise ValueError('Trang phải dương; page_size từ 1 đến 100')
    if total is not None:
        page = min(page, max(1, (total + size - 1) // size))
    return page, size


def transactions(filters):
    from . import branch_scope
    kind = filters.get('type', 'all')
    status = filters.get('status', 'all')
    status = {'paid': 'Đã thanh toán', 'unpaid': 'Chưa thanh toán'}.get(status, status)
    if kind not in ('all', 'service', 'package'):
        raise ValueError('Loại hóa đơn không hợp lệ')
    if status not in ('all', 'Đã thanh toán', 'Chưa thanh toán', 'Thất bại', 'Đã hủy'):
        raise ValueError('Trạng thái không hợp lệ')
    from datetime import date, datetime, timedelta
    start = date.fromisoformat(filters['start_date']) if filters.get('start_date') else None
    end = date.fromisoformat(filters['end_date']) if filters.get('end_date') else None
    if start and end and start > end:
        raise ValueError('Ngày bắt đầu phải trước ngày kết thúc')
    search = filters.get('search', '').strip().casefold()
    if len(search) > 100:
        raise ValueError('Tìm kiếm tối đa 100 ký tự')
    pagination(filters)  # Validate before executing SQL.
    projections = []
    for source in ('service', 'package') if kind == 'all' else (kind,):
        model = HoaDon if source == 'service' else GoiDichVuPurchase
        record_id = model.mahd if source == 'service' else model.id
        created = model.ngaylap if source == 'service' else model.created_at
        total = model.tongtien if source == 'service' else model.amount
        source_status = model.trangthai if source == 'service' else case(
            (model.status == 'paid', 'Đã thanh toán'), (model.status == 'pending', 'Chưa thanh toán'),
            (model.status == 'failed', 'Thất bại'), else_='Đã hủy')
        stmt = select(record_id.label('id'), literal(source).label('kind'), created.label('created'),
            source_status.label('status'), func.coalesce(model.payable_amount, total).label('amount')
        ).select_from(model).outerjoin(KhachHang, model.makh == KhachHang.makh)
        stmt = branch_scope.scope(stmt, model.branch_id, filters.get('branch_id'))
        if start:
            stmt = stmt.where(created >= datetime.combine(start, datetime.min.time()))
        if end:
            stmt = stmt.where(created < datetime.combine(end + timedelta(days=1), datetime.min.time()))
        if status != 'all':
            stmt = stmt.where(source_status == status)
        if search:
            id_text = cast(record_id, String)
            padded = literal('000000') + id_text
            code = literal('HD' if source == 'service' else 'PG') + case(
                (record_id >= 1000000, id_text), else_=func.substr(padded, func.length(padded) - 5, 6))
            fields = [code, id_text, func.coalesce(KhachHang.hoten, 'N/A'), KhachHang.sdt]
            fields.append(cast(model.malh, String) if source == 'service' else model.snapshot_json['tengoi'].as_string())
            combined = func.coalesce(fields[0], '')
            for field in fields[1:]:
                combined = combined + literal(' ') + func.coalesce(field, '')
            pattern = '%' + search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
            stmt = stmt.where(casefold_search(combined, search).like(pattern, escape='\\'))
        projections.append(stmt)
    source = union_all(*projections).subquery()
    paid = source.c.status == 'Đã thanh toán'
    counts = db.session.execute(select(func.count(), func.sum(case((paid, 1), else_=0)),
        func.sum(case((source.c.status == 'Chưa thanh toán', 1), else_=0)),
        func.sum(case((paid, source.c.amount), else_=0))).select_from(source)).one()
    stats = dict(total=counts[0], paid=counts[1] or 0, unpaid=counts[2] or 0,
                 revenue=str(counts[3]) if counts[1] else '0')
    page, size = pagination(filters, stats['total'])
    selected = db.session.execute(select(source.c.id, source.c.kind).order_by(
        source.c.created.desc().nullslast(), source.c.kind.desc(), source.c.id.desc()).offset((page - 1) * size).limit(size)).all()
    invoices = service_query().filter(HoaDon.mahd.in_([r.id for r in selected if r.kind == 'service'])).all() if any(r.kind == 'service' for r in selected) else []
    purchases = package_query().filter(GoiDichVuPurchase.id.in_([r.id for r in selected if r.kind == 'package'])).all() if any(r.kind == 'package' for r in selected) else []
    context = loyalty.payment_summary_context([*invoices, *purchases])
    serialized = {('service', row.mahd): serialize_service(row, context) for row in invoices}
    serialized.update({('package', row.id): serialize_package(row, context) for row in purchases})
    rows = [serialized[(r.kind, r.id)] for r in selected]
    return rows, stats
