"""Customer RFID cards and staff-started card enrollment for ESP32 RFID check-in (additive only)."""
from alembic import op
import sqlalchemy as sa

revision = '20261104_0027'
down_revision = '20261024_0026'
branch_labels = None
depends_on = None

HELD = "status IN ('active','locked')"


def upgrade():
    op.create_table('customer_rfid_card',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('makh', sa.Integer(), sa.ForeignKey('khachhang.makh'), nullable=False),
        sa.Column('uid', sa.String(32), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('assigned_by', sa.Integer(), sa.ForeignKey('nhanvien.manv', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('last_used_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('active','locked','lost','revoked')", name='ck_customer_rfid_card_status'))
    op.create_index('ix_customer_rfid_card_makh', 'customer_rfid_card', ['makh'])
    op.create_index('ix_customer_rfid_card_uid', 'customer_rfid_card', ['uid'])
    op.create_index('uq_customer_rfid_card_uid_held', 'customer_rfid_card', ['uid'], unique=True,
                    sqlite_where=sa.text(HELD), postgresql_where=sa.text(HELD))

    op.create_table('rfid_enrollment',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('makh', sa.Integer(), sa.ForeignKey('khachhang.makh'), nullable=False),
        sa.Column('device_id', sa.String(64), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('requested_by', sa.Integer(), sa.ForeignKey('nhanvien.manv', ondelete='SET NULL'), nullable=True),
        sa.Column('card_id', sa.Integer(), sa.ForeignKey('customer_rfid_card.id', ondelete='SET NULL'), nullable=True),
        sa.Column('uid', sa.String(32), nullable=True),
        sa.Column('error', sa.String(40), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('pending','completed','failed','cancelled')", name='ck_rfid_enrollment_status'))
    op.create_index('ix_rfid_enrollment_makh', 'rfid_enrollment', ['makh'])
    op.create_index('ix_rfid_enrollment_status_expires', 'rfid_enrollment', ['status', 'expires_at'])


def downgrade():
    op.drop_index('ix_rfid_enrollment_status_expires', table_name='rfid_enrollment')
    op.drop_index('ix_rfid_enrollment_makh', table_name='rfid_enrollment')
    op.drop_table('rfid_enrollment')
    op.drop_index('uq_customer_rfid_card_uid_held', table_name='customer_rfid_card')
    op.drop_index('ix_customer_rfid_card_uid', table_name='customer_rfid_card')
    op.drop_index('ix_customer_rfid_card_makh', table_name='customer_rfid_card')
    op.drop_table('customer_rfid_card')
