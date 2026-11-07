"""Keep one treatment gift per request key; legacy rows remain unchanged."""
from alembic import op
import sqlalchemy as sa

revision = '20261107_0028'
down_revision = '20261104_0027'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('thelieutrinhitem') as batch:
        batch.add_column(sa.Column('gift_request_key', sa.String(64), nullable=True))
        batch.create_index('uq_thelieutrinhitem_gift_request_key', ['gift_request_key'], unique=True)


def downgrade():
    with op.batch_alter_table('thelieutrinhitem') as batch:
        batch.drop_index('uq_thelieutrinhitem_gift_request_key')
        batch.drop_column('gift_request_key')
