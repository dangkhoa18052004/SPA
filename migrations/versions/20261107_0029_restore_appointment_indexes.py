"""Repair missing baseline appointment indexes without dropping existing objects.

Some databases were stamped after an import and lack indexes already declared by
the initial baseline. This repairs that drift; it does not alter rows or clocks.
"""
from alembic import op
import sqlalchemy as sa

revision = '20261107_0029'
down_revision = '20261107_0028'
branch_labels = None
depends_on = None

INDEXES = {'ix_lichhen_manv': ['manv'], 'ix_lichhen_ngaygio': ['ngaygio']}


def upgrade():
    existing = {i['name']: i for i in sa.inspect(op.get_bind()).get_indexes('lichhen')}
    # Validate all names before making any change (also on nontransactional DDL).
    for name, columns in INDEXES.items():
        if name in existing and (existing[name]['column_names'] != columns or existing[name]['unique']):
            raise RuntimeError(f'Appointment index {name} differs from the baseline; review schema manually')
    for name, columns in INDEXES.items():
        if name not in existing:
            op.create_index(name, 'lichhen', columns, unique=False)


def downgrade():
    # Both indexes belong to the original baseline, not to this revision.
    # Preserve them, including ones which existed before the repair.
    pass
