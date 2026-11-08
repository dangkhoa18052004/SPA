"""Scheduled and exact-tier service promotions; snapshot only new bookings.

No historic price/time backfill. Downgrade discards promotion/snapshot metadata.
"""
from alembic import op
import sqlalchemy as sa

revision = '20261108_0031'
down_revision = '20261108_0030'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('dichvu', sa.Column('discount_rules', sa.JSON(), nullable=True))
    op.add_column('chitietlichhen', sa.Column('price_snapshot', sa.JSON(), nullable=True))
    op.add_column('chitiethoadon', sa.Column('price_snapshot', sa.JSON(), nullable=True))


def downgrade():
    for table, column in [('chitiethoadon', 'price_snapshot'), ('chitietlichhen', 'price_snapshot'), ('dichvu', 'discount_rules')]:
        with op.batch_alter_table(table) as batch:
            batch.drop_column(column)
