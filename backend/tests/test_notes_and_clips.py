import json
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.api.routes import create_job_clip, delete_job_clip, list_job_clips, update_job_clip_notes, update_job_notes
from app.db import Base
from app.models.job import Job
from app.models.job_collaborator import JobCollaborator
from app.models.subscription import Subscription
from app.models.user import User
from app.schemas.jobs import JobClipNotesUpdateRequest, JobClipRequest, JobNotesUpdateRequest


class NotesAndClipsTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()
        self.owner = User(email="notes-owner@example.test")
        self.viewer = User(email="notes-viewer@example.test")
        self.db.add_all([self.owner, self.viewer])
        self.db.flush()
        self.job = Job(
            owner_id=self.owner.id,
            source_type="upload",
            status="completed",
            summary="Original summary",
            analysis_json=json.dumps({
                "overview": "Original summary",
                "decisions": ["Old decision"],
                "action_items": ["Old action"],
                "action_item_details": [{"title": "Old action", "owner": "Alex"}],
            }),
            custom_action_items_json='["Custom action"]',
            completed_action_items_json="[0]",
            pdf_asset_key="old-report.pdf",
            media_duration_seconds=120,
        )
        self.db.add(self.job)
        self.db.flush()
        self.db.add(JobCollaborator(job_id=self.job.id, user_id=self.viewer.id, role="viewer"))
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()

    def test_edit_updates_notes_and_invalidates_pdf(self) -> None:
        with self.assertRaises(HTTPException) as free_denied:
            update_job_notes(self.job.id, JobNotesUpdateRequest(decisions=["Hidden on Free"]), db=self.db, current_user=self.owner)
        self.assertEqual(free_denied.exception.status_code, 403)
        self.assertEqual(json.loads(self.job.analysis_json)["decisions"], ["Old decision"])

        subscription = self.db.query(Subscription).filter_by(user_id=self.owner.id).one()
        subscription.tier = "pro"
        self.db.commit()
        response = update_job_notes(
            self.job.id,
            JobNotesUpdateRequest(summary="  Revised summary  ", decisions=["New decision"], action_items=["New action"]),
            db=self.db,
            current_user=self.owner,
        )
        self.assertEqual(response.summary, "Revised summary")
        self.assertEqual(response.analysis.decisions, ["New decision"])
        self.assertEqual(response.analysis.action_items, ["New action"])
        self.assertEqual(response.analysis.action_item_details, [])
        self.assertEqual(response.custom_action_items, [])
        self.assertEqual(response.completed_action_items, [])
        self.assertIsNone(response.pdf_url)
        self.assertEqual(json.loads(self.job.analysis_json)["overview"], "Revised summary")

        with self.assertRaises(HTTPException) as denied:
            update_job_notes(self.job.id, JobNotesUpdateRequest(summary="Changed by viewer"), db=self.db, current_user=self.viewer)
        self.assertEqual(denied.exception.status_code, 404)

    def test_clips_allow_viewer_reads_and_owner_writes(self) -> None:
        clip = create_job_clip(
            self.job.id, JobClipRequest(title="  Main point  ", start_seconds=20, end_seconds=45),
            db=self.db, current_user=self.owner,
        )
        self.assertEqual(clip.title, "Main point")
        self.assertEqual(list_job_clips(self.job.id, db=self.db, current_user=self.viewer)[0].clip_id, clip.clip_id)
        with self.assertRaises(HTTPException) as denied:
            create_job_clip(self.job.id, JobClipRequest(title="Viewer", start_seconds=1, end_seconds=2), db=self.db, current_user=self.viewer)
        self.assertEqual(denied.exception.status_code, 404)
        with self.assertRaises(HTTPException) as invalid:
            create_job_clip(self.job.id, JobClipRequest(title="Invalid", start_seconds=50, end_seconds=20), db=self.db, current_user=self.owner)
        self.assertEqual(invalid.exception.status_code, 422)
        moment = create_job_clip(
            self.job.id, JobClipRequest(title="Bookmark", start_seconds=0, end_seconds=0), db=self.db, current_user=self.owner
        )
        self.assertEqual((moment.start_seconds, moment.end_seconds), (0, 0))
        delete_job_clip(self.job.id, moment.clip_id, db=self.db, current_user=self.owner)
        delete_job_clip(self.job.id, clip.clip_id, db=self.db, current_user=self.owner)
        self.assertEqual(list_job_clips(self.job.id, db=self.db, current_user=self.owner), [])


    def test_clip_notes_are_pro_only_and_editable(self) -> None:
        with self.assertRaises(HTTPException) as free_denied:
            create_job_clip(
                self.job.id, JobClipRequest(title="Tip", start_seconds=5, end_seconds=5, notes="Try tonight"),
                db=self.db, current_user=self.owner,
            )
        self.assertEqual(free_denied.exception.status_code, 403)

        plain = create_job_clip(self.job.id, JobClipRequest(title="Tip", start_seconds=5, end_seconds=5), db=self.db, current_user=self.owner)
        self.assertIsNone(plain.notes)
        with self.assertRaises(HTTPException) as free_edit:
            update_job_clip_notes(self.job.id, plain.clip_id, JobClipNotesUpdateRequest(notes="Later"), db=self.db, current_user=self.owner)
        self.assertEqual(free_edit.exception.status_code, 403)

        subscription = self.db.query(Subscription).filter_by(user_id=self.owner.id).one()
        subscription.tier = "pro"
        self.db.commit()
        noted = create_job_clip(
            self.job.id, JobClipRequest(title="Eye rule", start_seconds=20, end_seconds=28, notes="  Try the tapping method  "),
            db=self.db, current_user=self.owner,
        )
        self.assertEqual(noted.notes, "Try the tapping method")
        edited = update_job_clip_notes(self.job.id, plain.clip_id, JobClipNotesUpdateRequest(notes="Compare routines"), db=self.db, current_user=self.owner)
        self.assertEqual(edited.notes, "Compare routines")
        cleared = update_job_clip_notes(self.job.id, plain.clip_id, JobClipNotesUpdateRequest(notes="   "), db=self.db, current_user=self.owner)
        self.assertIsNone(cleared.notes)

        listed = {clip.title: clip.notes for clip in list_job_clips(self.job.id, db=self.db, current_user=self.viewer)}
        self.assertEqual(listed["Eye rule"], "Try the tapping method")
        with self.assertRaises(HTTPException) as viewer_denied:
            update_job_clip_notes(self.job.id, noted.clip_id, JobClipNotesUpdateRequest(notes="Viewer"), db=self.db, current_user=self.viewer)
        self.assertEqual(viewer_denied.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
