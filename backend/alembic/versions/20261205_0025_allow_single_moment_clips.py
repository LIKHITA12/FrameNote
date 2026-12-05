"""allow single-moment clips: job_clips end_seconds may equal start_seconds

The original table required end_seconds > start_seconds, so saving a bookmark
(end == start) was rejected by the database even after the API allowed it.

Revision ID: 20261205_0025
Revises: 20261129_0024
"""

from alembic import op

revision = "20261205_0025"
down_revision = "20261129_0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("job_clips") as batch:
        batch.drop_constraint("ck_job_clips_positive_range", type_="check")
        batch.create_check_constraint("ck_job_clips_valid_range", "end_seconds >= start_seconds")


def downgrade() -> None:
    # Single-moment clips would violate the old rule; widen them to one second first.
    op.execute("UPDATE job_clips SET end_seconds = start_seconds + 1 WHERE end_seconds = start_seconds")
    with op.batch_alter_table("job_clips") as batch:
        batch.drop_constraint("ck_job_clips_valid_range", type_="check")
        batch.create_check_constraint("ck_job_clips_positive_range", "end_seconds > start_seconds")
