"""add job.upload_size_bytes for the Storage meter

Revision ID: 20261127_0023
Revises: 20261121_0022
"""

from alembic import op
import sqlalchemy as sa

revision = "20261127_0023"
down_revision = "20261121_0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("upload_size_bytes", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("jobs", "upload_size_bytes")
