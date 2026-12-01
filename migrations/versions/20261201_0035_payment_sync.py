"""DB03: durable SePay progress and expiring cross-worker lease."""
from alembic import op
import sqlalchemy as sa

revision = '20261201_0035'
down_revision = '20261201_0034'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('payment_sync_state',
        sa.Column('name', sa.String(80), primary_key=True),
        sa.Column('window_start', sa.DateTime(), nullable=False),
        sa.Column('overlap_start', sa.DateTime(), nullable=False),
        sa.Column('lease_token', sa.String(64)),
        sa.Column('lease_until', sa.DateTime()),
        sa.Column('last_success_at', sa.DateTime()),
        sa.Column('error_code', sa.String(80)))


def downgrade():
    op.drop_table('payment_sync_state')
