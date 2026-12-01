"""DB01: durable per-account session revocation (approved for isolated tests)."""
from alembic import op
import sqlalchemy as sa

revision = '20261201_0034'
down_revision = '20261129_0033'
branch_labels = None
depends_on = None


def upgrade():
    for table in ('khachhang', 'nhanvien'):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column('auth_version', sa.Integer(), server_default='1', nullable=False))
            batch.create_check_constraint(f'ck_{table}_auth_version', 'auth_version >= 1')


def downgrade():
    # Never downgrade a live application to code that accepts revoked sessions.
    for table in ('nhanvien', 'khachhang'):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f'ck_{table}_auth_version', type_='check')
            batch.drop_column('auth_version')
