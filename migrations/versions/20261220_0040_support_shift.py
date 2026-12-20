"""Per-day cross-branch support assignments."""
from alembic import op
import sqlalchemy as sa

revision = '20261220_0040'
down_revision = '20261219_0039'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('support_shift',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('shift_id', sa.Integer(), sa.ForeignKey('calam.maca'), unique=True),
        sa.Column('staff_id', sa.Integer(), sa.ForeignKey('nhanvien.manv'), nullable=False),
        sa.Column('home_id', sa.Integer(), sa.ForeignKey('branch.id'), nullable=False),
        sa.Column('branch_id', sa.Integer(), sa.ForeignKey('branch.id'), nullable=False),
        sa.Column('work_date', sa.Date(), nullable=False),
        sa.Column('start_time', sa.Time(), nullable=False),
        sa.Column('end_time', sa.Time(), nullable=False),
        sa.Column('allowance', sa.Integer(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.CheckConstraint('home_id <> branch_id AND start_time < end_time AND allowance >= 0', name='ck_support_terms'))
    for key in ('staff', 'home', 'branch'):
        op.create_index(f'ix_support_{key}_day', 'support_shift', [key + '_id', 'work_date'])


def downgrade():
    if op.get_bind().execute(sa.text('SELECT 1 FROM support_shift LIMIT 1')).first():
        raise RuntimeError('Cannot discard support assignment and payroll history')
    op.drop_table('support_shift')
