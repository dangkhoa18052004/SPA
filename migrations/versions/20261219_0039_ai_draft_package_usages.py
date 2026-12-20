"""Store selected treatment items on AI drafts without reserving sessions."""
from alembic import op
import sqlalchemy as sa

revision = '20261219_0039'
down_revision = '20261219_0038'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('ai_booking_draft', sa.Column('package_usages', sa.JSON(), nullable=True))


def downgrade():
    with op.batch_alter_table('ai_booking_draft') as batch:
        batch.drop_column('package_usages')
