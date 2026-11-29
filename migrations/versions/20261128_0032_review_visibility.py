"""Allow managers to hide reviews without deleting customer feedback."""
from alembic import op
import sqlalchemy as sa

revision = '20261128_0032'
down_revision = '20261108_0031'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('danhgia', sa.Column('hidden', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    with op.batch_alter_table('danhgia') as batch:
        batch.drop_column('hidden')
