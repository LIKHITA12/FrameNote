"""Storage meter: upload sizes come from R2 (HEAD, no download), are cached on the job, and older jobs are backfilled."""

import tempfile
import unittest
from unittest.mock import MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.db import Base
from app.models.job import Job
from app.models.subscription import Subscription
from app.models.user import User
from app.services import storage
from app.services.usage import build_usage_summary

MB = 1024 * 1024


class StorageMeterTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()
        self.user = User(email="meter@example.test")
        self.db.add(self.user)
        self.db.commit()
        self.db.add(Subscription(user_id=self.user.id, tier="free", status="active"))
        self.db.commit()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        local_dir = patch.object(settings, "local_upload_dir", self.tmp.name)
        local_dir.start()
        self.addCleanup(local_dir.stop)

    def _job(self, **fields) -> Job:
        values = {"source_type": "upload", "status": "completed", "summary": "", "key_points_json": "[]", **fields}
        job = Job(owner_id=self.user.id, **values)
        self.db.add(job)
        self.db.commit()
        return job

    def _s3(self, sizes: dict[str, int]) -> MagicMock:
        s3 = MagicMock()
        s3.head_object.side_effect = lambda Bucket, Key: {"ContentLength": sizes[Key]}
        return s3

    def test_r2_uploads_are_measured_and_cached(self) -> None:
        key = f"uploads/{self.user.id}/video.mp4"
        job = self._job(upload_object_key=key)
        s3 = self._s3({key: 200 * MB})
        with patch.object(storage, "_can_use_r2", return_value=True), patch.object(storage, "_r2_client", return_value=s3):
            summary = build_usage_summary(self.db, self.user)
            build_usage_summary(self.db, self.user)  # second load uses the cached size
        self.assertAlmostEqual(summary.storage_gb.used, round(200 / 1024, 2), places=2)
        self.assertEqual(s3.head_object.call_count, 1)
        self.db.refresh(job)
        self.assertEqual(job.upload_size_bytes, 200 * MB)

    def test_video_and_transcript_files_both_count(self) -> None:
        video, transcript = f"uploads/{self.user.id}/v.mp4", f"uploads/{self.user.id}/t.vtt"
        self._job(upload_object_key=video, transcript_object_key=transcript)
        s3 = self._s3({video: 100 * MB, transcript: 1 * MB})
        with patch.object(storage, "_can_use_r2", return_value=True), patch.object(storage, "_r2_client", return_value=s3):
            summary = build_usage_summary(self.db, self.user)
        self.assertAlmostEqual(summary.storage_gb.used, round(101 / 1024, 2), places=2)

    def test_links_use_no_storage(self) -> None:
        self._job(source_type="youtube", source_url="https://youtu.be/x")
        with patch.object(storage, "_r2_client") as client:
            summary = build_usage_summary(self.db, self.user)
        self.assertEqual(summary.storage_gb.used, 0)
        client.assert_not_called()

    def test_unreachable_r2_shows_zero_and_retries_later(self) -> None:
        key = f"uploads/{self.user.id}/video.mp4"
        job = self._job(upload_object_key=key)
        s3 = MagicMock()
        s3.head_object.side_effect = RuntimeError("R2 down")
        with patch.object(storage, "_can_use_r2", return_value=True), patch.object(storage, "_r2_client", return_value=s3):
            summary = build_usage_summary(self.db, self.user)
        self.assertEqual(summary.storage_gb.used, 0)
        self.db.refresh(job)
        self.assertIsNone(job.upload_size_bytes)  # not cached, so it is measured again next time

    def test_missing_r2_file_counts_as_zero_and_is_cached(self) -> None:
        from botocore.exceptions import ClientError

        key = f"uploads/{self.user.id}/deleted.mp4"
        job = self._job(upload_object_key=key)
        s3 = MagicMock()
        s3.head_object.side_effect = ClientError({"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}}, "HeadObject")
        with patch.object(storage, "_can_use_r2", return_value=True), patch.object(storage, "_r2_client", return_value=s3):
            build_usage_summary(self.db, self.user)
            build_usage_summary(self.db, self.user)
        self.db.refresh(job)
        self.assertEqual(job.upload_size_bytes, 0)
        self.assertEqual(s3.head_object.call_count, 1)

    def test_local_development_uploads_are_measured_from_disk(self) -> None:
        key = f"uploads/{self.user.id}/local.mp4"
        path = storage._local_upload_path(key)
        path.parent.mkdir(parents=True)
        with path.open("wb") as handle:  # 50 MB sparse file: takes no real disk space
            handle.truncate(50 * MB)
        self._job(upload_object_key=key)
        with patch.object(storage, "_can_use_r2", return_value=False):
            summary = build_usage_summary(self.db, self.user)
        self.assertGreater(summary.storage_gb.used, 0)


if __name__ == "__main__":
    unittest.main()
