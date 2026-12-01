"""Online activation of counter customer profiles (additive; no data changes)."""
from alembic import op
import sqlalchemy as sa

revision = '20261201_0036'
down_revision = '20261201_0035'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('customer_account_activation',
        sa.Column('makh', sa.Integer(), sa.ForeignKey('khachhang.makh'), primary_key=True),
        sa.Column('token_hash', sa.String(64)),
        sa.Column('token_expires_at', sa.DateTime()),
        sa.Column('pending_hoten', sa.String(100)),
        sa.Column('pending_email', sa.String(100)),
        sa.Column('pending_password_hash', sa.String(255)),
        sa.Column('otp_hash', sa.String(255)),
        sa.Column('otp_expires_at', sa.DateTime()),
        sa.Column('otp_attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('otp_sent_at', sa.DateTime()),
        sa.Column('otp_send_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('completed_at', sa.DateTime()),
        sa.Column('updated_at', sa.DateTime(), nullable=False))
    op.create_index('uq_customer_activation_token', 'customer_account_activation', ['token_hash'], unique=True)


def downgrade():
    op.drop_index('uq_customer_activation_token', table_name='customer_account_activation')
    op.drop_table('customer_account_activation')
