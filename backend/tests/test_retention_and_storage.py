"""Uploaded files expire by plan (Free 7 days, Pro 90 days) while notes stay; uploads can't exceed plan storage."""

import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.db import Base
from app.models.job import Job
from app.models.subscription import Subscription
from app.models.user import User
from app.services.retention import sweep_expired_uploads
from app.services.usage import ensure_storage_available

NOW = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
GB = 1024**3


class RetentionAndStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()
        self.free = self._user("free@example.test", "free")
        self.pro = self._user("pro@example.test", "pro")

    def tearDown(self) -> None:
        self.db.close()

    def _user(self, email: str, tier: str) -> User:
        user = User(email=email)
        self.db.add(user)
        self.db.commit()
        self.db.add(Subscription(user_id=user.id, tier=tier, status="active"))
        self.db.commit()
        return user

    def _job(self, owner: User, days_old: float, size: int = 1000, status: str = "completed", **extra) -> Job:
        job = Job(
            owner_id=owner.id,
            source_type="upload",
            status=status,
            summary="Notes stay.",
            upload_object_key=f"uploads/{owner.id}/video-{days_old}.mp4",
            upload_size_bytes=size,
            created_at=NOW - timedelta(days=days_old),
            **extra,
        )
        self.db.add(job)
        self.db.commit()
        return job

    @patch("app.services.retention.delete_uploaded_object", return_value=True)
    def test_files_expire_by_plan_and_notes_stay(self, delete) -> None:
        free_old = self._job(self.free, 8)
        free_new = self._job(self.free, 6)
        pro_mid = self._job(self.pro, 30)
        pro_old = self._job(self.pro, 91)
        processing = self._job(self.free, 30, status="processing")

        self.assertEqual(sweep_expired_uploads(self.db, now=NOW), 2)

        for job in (free_old, pro_old):
            self.db.refresh(job)
            self.assertIsNone(job.upload_object_key)
            self.assertEqual(job.upload_size_bytes, 0)
            self.assertIsNotNone(job.upload_removed_at)
            self.assertEqual(job.summary, "Notes stay.")
        for job in (free_new, pro_mid, processing):
            self.db.refresh(job)
            self.assertIsNotNone(job.upload_object_key)
            self.assertIsNone(job.upload_removed_at)
        self.assertEqual(delete.call_count, 2)

    @patch("app.services.retention.delete_uploaded_object", return_value=False)
    def test_failed_delete_is_retried_later(self, _delete) -> None:
        job = self._job(self.free, 10)
        self.assertEqual(sweep_expired_uploads(self.db, now=NOW), 0)
        self.db.refresh(job)
        self.assertIsNotNone(job.upload_object_key)
        self.assertIsNone(job.upload_removed_at)

    def test_free_upload_over_half_gigabyte_is_refused(self) -> None:
        self._job(self.free, 1, size=int(0.4 * GB))
        ensure_storage_available(self.db, self.free, int(0.05 * GB))  # fits
        with self.assertRaises(HTTPException) as raised:
            ensure_storage_available(self.db, self.free, int(0.2 * GB))
        self.assertEqual(raised.exception.status_code, 413)
        self.assertIn("of 0.5 GB left", raised.exception.detail)
        self.assertIn("Upgrade to Solo Pro", raised.exception.detail)

    def test_pro_gets_twenty_gigabytes(self) -> None:
        self._job(self.pro, 1, size=10 * GB)
        ensure_storage_available(self.db, self.pro, 5 * GB)
        with self.assertRaises(HTTPException):
            ensure_storage_available(self.db, self.pro, 11 * GB)

    @patch("app.services.storage.delete_uploaded_object", return_value=True)
    def test_account_deletion_removes_files_and_feedback(self, delete) -> None:
        from app.models.feedback import Feedback
        from app.services.user_settings import delete_account

        self._job(self.free, 1)
        self.db.add(Feedback(user_id=self.free.id, rating=5, comment="Great", is_public=True, status="new"))
        self.db.commit()
        delete_account(self.db, self.free)
        delete.assert_called_once()
        self.assertEqual(self.db.query(Feedback).count(), 0)
        self.assertEqual(self.db.query(Job).count(), 0)


if __name__ == "__main__":
    unittest.main()
