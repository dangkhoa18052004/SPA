"""Keep the customer's selected branch until the AI draft is confirmed."""
from alembic import op
import sqlalchemy as sa

revision = '20261219_0038'
down_revision = '20261204_0037'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('ai_booking_draft') as batch:
        batch.add_column(sa.Column('branch_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_ai_booking_draft_branch_id', 'branch', ['branch_id'], ['id'])
        batch.create_index('ix_ai_booking_draft_branch_id', ['branch_id'])


def downgrade():
    with op.batch_alter_table('ai_booking_draft') as batch:
        batch.drop_index('ix_ai_booking_draft_branch_id')
        batch.drop_constraint('fk_ai_booking_draft_branch_id', type_='foreignkey')
        batch.drop_column('branch_id')
