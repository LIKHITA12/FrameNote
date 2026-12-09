"""Plan-based file retention: uploaded videos and transcript files are deleted after the plan's period.

Free Starter keeps uploaded files 7 days, Solo Pro 90 days (published on the pricing page). Only the
files go: the note itself (summary, transcript text, key moments, clips, chat) stays on the account.
Linked videos (YouTube etc.) store no file, so they are never touched.
"""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.job import Job
from app.services.auth import get_user_subscription
from app.services.storage import delete_uploaded_object

logger = logging.getLogger("framenote.retention")

RETENTION_DAYS: dict[str, int] = {"free": 7, "pro": 90}
SWEEP_BATCH = 200


def retention_days_for_tier(tier: str) -> int:
    return RETENTION_DAYS.get(tier, RETENTION_DAYS["free"])


def _aware(value: datetime) -> datetime:
    # SQLite hands back naive datetimes; assume they are already UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def sweep_expired_uploads(db: Session, now: datetime | None = None) -> int:
    """Delete uploaded files older than the owner's plan allows. Returns how many notes lost their file."""
    now = now or datetime.now(timezone.utc)
    # Nothing can be older than the shortest period, so only those rows are loaded.
    oldest_allowed = now - timedelta(days=min(RETENTION_DAYS.values()))
    candidates = db.scalars(
        select(Job)
        .where(
            Job.upload_removed_at.is_(None),
            Job.status.in_(("completed", "failed")),
            or_(Job.upload_object_key.is_not(None), Job.transcript_object_key.is_not(None)),
            Job.created_at < oldest_allowed,
        )
        .order_by(Job.created_at)
        .limit(SWEEP_BATCH)
    ).all()

    tiers: dict[str, str] = {}
    removed = 0
    for job in candidates:
        if job.owner_id not in tiers:
            tiers[job.owner_id] = get_user_subscription(db=db, user_id=job.owner_id).tier
        if _aware(job.created_at) > now - timedelta(days=retention_days_for_tier(tiers[job.owner_id])):
            continue
        keys = [key for key in (job.upload_object_key, job.transcript_object_key) if key]
        if not all(delete_uploaded_object(key) for key in keys):
            logger.warning("Could not delete files for job %s; will retry next sweep", job.id)
            continue
        job.upload_object_key = None
        job.transcript_object_key = None
        job.upload_size_bytes = 0
        job.upload_removed_at = now
        removed += 1
    if removed:
        db.commit()
        logger.info("Retention sweep removed uploaded files from %s note(s)", removed)
    return removed
