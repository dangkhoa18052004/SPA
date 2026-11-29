"""Keep uploaded avatars and skin photos across ephemeral web service deploys.

Existing filenames and business rows are unchanged. Legacy files are imported
separately from the verified backup before enabling database upload storage.
"""
from alembic import op
import sqlalchemy as sa

revision = '20261129_0033'
down_revision = '20261128_0032'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('stored_upload',
        sa.Column('key', sa.String(255), primary_key=True),
        sa.Column('content_type', sa.String(80), nullable=False),
        sa.Column('content', sa.LargeBinary(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table('stored_upload')
