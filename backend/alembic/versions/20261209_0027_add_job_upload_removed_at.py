"""add jobs.upload_removed_at: when the uploaded file was deleted by the retention sweep (notes are kept)

Revision ID: 20261209_0027
Revises: 20261205_0026
"""

from alembic import op
import sqlalchemy as sa

revision = "20261209_0027"
down_revision = "20261205_0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("upload_removed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("jobs", "upload_removed_at")
