"""add job.source_info_json: channel, upload date, description and chapters of a linked video

Revision ID: 20261129_0024
Revises: 20261127_0023
"""

from alembic import op
import sqlalchemy as sa

revision = "20261129_0024"
down_revision = "20261127_0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("source_info_json", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("jobs", "source_info_json")
