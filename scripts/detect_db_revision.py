"""Nhận diện revision Alembic của một database cũ chưa có bảng alembic_version.

Chỉ đọc schema, không thay đổi dữ liệu. Dùng:

    python scripts/detect_db_revision.py            # dùng DATABASE_URL
    python scripts/detect_db_revision.py --url sqlite:///instance/spa.db

Kết quả là lệnh cần chạy, ví dụ `flask db stamp 20261003_0009` rồi `flask db upgrade`.
"""
import argparse
import os
import sys
from itertools import groupby

from sqlalchemy import create_engine, inspect

BASELINE = "f3b12dbde06b"

# (revision, kiểu dấu hiệu, bảng, cột) theo đúng thứ tự chuỗi migration.
MARKERS = [
    ("20261001_0001", "table", "payment_webhook_event", None),
    ("20261001_0002", "column", "lichhen", "ghichu"),
    ("20261001_0003", "table", "danhgia", None),
    ("20261002_0004", "table", "goidichvu", None),
    ("20261002_0005", "column", "goidichvu", "anhgoi"),
    ("20261003_0006", "column", "goidichvu", "post_care_instructions"),
    ("20261003_0007", "column", "thelieutrinhitem", "source_type"),
    ("20261003_0008", "table", "reviewreply", None),
    ("20261003_0009", "table", "loyalty_wallet", None),
    ("20261004_0010", "column", "lichhen", "booking_source"),
    ("20261004_0011", "column", "goidichvu", "customer_sale_enabled"),
    ("20261004_0012", "column", "loyalty_reward", "minimum_spend"),
    ("20261004_0013", "column", "loyalty_reward", "percentage_value"),
    ("20261005_0014", "table", "commission_entry", None),
    ("20261005_0015", "column", "loyalty_config", "tier_thresholds"),
    ("20261005_0016", "table", "ai_booking_draft", None),
    ("20261007_0017", "table", "customer_behavior", None),
    ("20261014_0018", "table", "attendance_session", None),
    ("20261014_0019", "column", "attendance_adjustment", "request_kind"),
    ("20261015_0020", "table", "customer_preference", None),
    ("20261015_0021", "table", "report_export_audit", None),
    ("20261015_0022", "table", "ai_chat_job", None),
    ("20261015_0023", "table", "staff_mfa", None),
    ("20261015_0023", "table", "staff_recovery_code", None),
    ("20261015_0023", "table", "staff_step_up", None),
    ("20261015_0023", "table", "staff_security_audit", None),
    ("20261021_0024", "table", "skin_analysis", None),
    ("20261023_0025", "column", "loyalty_reward", "allow_points_redemption"),
    ("20261023_0025", "column", "loyalty_reward_redemption", "issuance_source"),
    ("20261024_0026", "table", "skin_service_map", None),
    ("20261104_0027", "table", "customer_rfid_card", None),
    ("20261104_0027", "table", "rfid_enrollment", None),
    ("20261107_0028", "column", "thelieutrinhitem", "gift_request_key"),
    ("20261107_0028", "index", "thelieutrinhitem", "uq_thelieutrinhitem_gift_request_key"),
    ("20261108_0031", "column", "dichvu", "discount_rules"),
    ("20261108_0031", "column", "chitietlichhen", "price_snapshot"),
    ("20261108_0031", "column", "chitiethoadon", "price_snapshot"),
    ("20261128_0032", "column", "danhgia", "hidden"),
    ("20261129_0033", "table", "stored_upload", None),
]


def detect(engine):
    """Trả về (trạng thái, revision). Trạng thái: empty | managed | legacy | unknown."""
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    if "alembic_version" in tables:
        with engine.connect() as conn:
            version = conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar()
        return "managed", version
    if not tables:
        return "empty", None
    if "lichhen" not in tables or "khachhang" not in tables:
        return "unknown", None

    columns = {}
    indexes = {}

    def has(kind, table, column):
        if table not in tables:
            return False
        if kind == "table":
            return True
        if kind == 'index':
            if table not in indexes:
                indexes[table] = {index['name'] for index in insp.get_indexes(table)}
            return column in indexes[table]
        if table not in columns:
            columns[table] = {c["name"] for c in insp.get_columns(table)}
        return column in columns[table]

    retired = {'staff_mfa', 'staff_recovery_code', 'staff_step_up', 'staff_security_audit'}
    pricing_markers = [m for m in MARKERS if m[0] == '20261108_0031']
    pricing_signs = [has(k, t, c) for _, k, t, c in pricing_markers]
    review_visibility = has('column', 'danhgia', 'hidden')
    durable_uploads = has('table', 'stored_upload', None)
    auth_signs = [has('column', table, 'auth_version') for table in ('khachhang', 'nhanvien')]
    sync_state = has('table', 'payment_sync_state', None)
    if sync_state and (not all(auth_signs) or not all(has('column', 'payment_sync_state', column) for column in
            ('name', 'window_start', 'overlap_start', 'lease_token', 'lease_until', 'last_success_at', 'error_code'))):
        return 'unknown', None
    activation = has('table', 'customer_account_activation', None)
    if activation and (not sync_state or not all(has('column', 'customer_account_activation', column) for column in
            ('makh', 'token_hash', 'pending_email', 'otp_hash', 'otp_attempts', 'completed_at'))):
        return 'unknown', None
    draft_branch = has('column', 'ai_booking_draft', 'branch_id')
    draft_usages = has('column', 'ai_booking_draft', 'package_usages')
    if 'support_shift' in tables and (not draft_usages or not all(has('column', 'support_shift', column)
            for column in ('id', 'shift_id', 'staff_id', 'home_id', 'branch_id', 'work_date',
                           'start_time', 'end_time', 'allowance', 'reason'))):
        return 'unknown', None
    if draft_usages and not draft_branch:
        return 'unknown', None
    health_advice = has('column', 'dichvu', 'health_advice')
    if health_advice and 'support_shift' not in tables:
        return 'unknown', None
    branch_signs = []
    branch_tables = ['lichhen', 'hoadon', 'goidichvupurchase']
    if draft_branch:
        branch_tables.append('ai_booking_draft')
    for table in branch_tables:
        branch_signs.append(has('column', table, 'branch_id'))
        branch_signs.append(table in tables and any(
            index['name'] == f'ix_{table}_branch_id' and index['column_names'] == ['branch_id']
            and not index['unique'] for index in insp.get_indexes(table)))
        branch_signs.append(table in tables and any(
            fk['constrained_columns'] == ['branch_id'] and fk['referred_table'] == 'branch'
            and fk['referred_columns'] == ['id'] for fk in insp.get_foreign_keys(table)))
    if any(branch_signs) and (not all(branch_signs) or not activation):
        return 'unknown', None
    if any(auth_signs) and (not all(auth_signs) or not durable_uploads):
        return 'unknown', None
    if durable_uploads and not review_visibility:
        return 'unknown', None
    if review_visibility and not all(pricing_signs):
        return 'unknown', None
    if any(pricing_signs) and retired.intersection(tables):
        return 'unknown', None
    later = [m for m in MARKERS if m[0] > '20261015_0023']
    if not retired.intersection(tables) and any(has(k, t, c) for _, k, t, c in later):
        # A schema after 0023 with all factors removed is only recognizable as
        # 0030 if every remaining marker and the 0029 baseline repair are present.
        remaining = [m for m in MARKERS if m[0] not in ('20261015_0023', '20261108_0031', '20261128_0032', '20261129_0033')]
        repaired = {i['name']: i for i in insp.get_indexes('lichhen')}
        correct_indexes = all(name in repaired and repaired[name]['column_names'] == cols
                              and not repaired[name]['unique'] for name, cols in
                              {'ix_lichhen_manv': ['manv'], 'ix_lichhen_ngaygio': ['ngaygio']}.items())
        if all(has(k, t, c) for _, k, t, c in remaining) and correct_indexes:
            if any(pricing_signs) and not all(pricing_signs):
                return 'unknown', None
            if all(auth_signs):
                for table in ('khachhang', 'nhanvien'):
                    column = next(c for c in insp.get_columns(table) if c['name'] == 'auth_version')
                    constraints = {c['name'] for c in insp.get_check_constraints(table)}
                    if column['nullable'] or f'ck_{table}_auth_version' not in constraints:
                        return 'unknown', None
                if health_advice:
                    return 'legacy', '20261223_0041'
                if draft_usages:
                    return 'legacy', '20261220_0040' if 'support_shift' in tables else '20261219_0039'
                if draft_branch:
                    return 'legacy', '20261219_0038'
                return 'legacy', '20261204_0037' if all(branch_signs) else '20261201_0036' if activation else '20261201_0035' if sync_state else '20261201_0034'
            return 'legacy', '20261129_0033' if durable_uploads else '20261128_0032' if review_visibility else '20261108_0031' if all(pricing_signs) else '20261108_0030'
        return 'unknown', None

    revision = BASELINE
    for rev, markers in groupby(MARKERS, key=lambda row: row[0]):
        signs = [has(kind, table, column) for _, kind, table, column in markers]
        if any(signs) and not all(signs):
            # Stamping the previous revision would replay DDL against half-created objects.
            return 'unknown', None
        if not all(signs):
            break
        revision = rev
    return "legacy", revision


def advice(state, revision):
    if state == "empty":
        return "Database rỗng: chạy `flask db upgrade`."
    if state == "managed":
        return f"Database đã được Alembic quản lý (revision {revision}): chạy `flask db upgrade`."
    if state == "legacy":
        return (f"Database cũ khớp schema tới revision {revision}.\n"
                f"Sao lưu trước, sau đó chạy:\n  flask db stamp {revision}\n  flask db upgrade")
    return "Không nhận diện được schema Bin Spa; dừng lại và kiểm tra thủ công."


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default=os.getenv("DATABASE_URL"))
    args = parser.parse_args(argv)
    if not args.url:
        parser.error("Cần --url hoặc biến môi trường DATABASE_URL")
    url = args.url.replace("postgres://", "postgresql://", 1)
    engine = create_engine(url)
    try:
        state, revision = detect(engine)
    finally:
        engine.dispose()
    print(advice(state, revision))
    return 0 if state != "unknown" else 1


if __name__ == "__main__":
    sys.exit(main())
