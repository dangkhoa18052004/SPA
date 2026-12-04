"""Persist the branch of appointments, invoices and package sales.

Additive only. Historical rows remain unassigned; no revenue is reattributed.
"""
from alembic import op
import sqlalchemy as sa

revision = '20261204_0037'
down_revision = '20261201_0036'
branch_labels = None
depends_on = None

TABLES = ('lichhen', 'hoadon', 'goidichvupurchase')


def upgrade():
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column('branch_id', sa.Integer(), nullable=True))
            batch.create_foreign_key(f'fk_{table}_branch_id', 'branch', ['branch_id'], ['id'])
            batch.create_index(f'ix_{table}_branch_id', ['branch_id'])


def downgrade():
    for table in reversed(TABLES):
        with op.batch_alter_table(table) as batch:
            batch.drop_index(f'ix_{table}_branch_id')
            batch.drop_constraint(f'fk_{table}_branch_id', type_='foreignkey')
            batch.drop_column('branch_id')
