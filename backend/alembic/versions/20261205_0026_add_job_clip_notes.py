"""add job_clips.notes: free-text notes on a saved clip (Solo Pro)

Revision ID: 20261205_0026
Revises: 20261205_0025
"""

from alembic import op
import sqlalchemy as sa

revision = "20261205_0026"
down_revision = "20261205_0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("job_clips", sa.Column("notes", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("job_clips", "notes")
