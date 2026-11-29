"""Creator chapters (e.g. YouTube description timestamps) align key moments and chapters."""

import unittest
from unittest.mock import patch

from app.services import analysis, processing
from app.services.creator_chapters import chapters_from_ytdlp, snap_seconds
from app.services.video_url import _source_details

YTDLP_INFO = {
    "channel": "Glow Ashley",
    "upload_date": "20260805",
    "description": "My secrets\n0:00 Intro\n0:55 Secret #1\n2:04 Secret #2",
    "chapters": [
        {"start_time": 0.0, "end_time": 55.0, "title": "Intro"},
        {"start_time": 55.0, "end_time": 124.0, "title": "Secret #1"},
        {"start_time": 124.0, "end_time": 487.0, "title": "Secret #2"},
    ],
}


class CreatorChapterTests(unittest.TestCase):
    def test_reads_channel_date_description_and_chapters(self) -> None:
        details = _source_details(YTDLP_INFO, 487)
        self.assertEqual(details["channel"], "Glow Ashley")
        self.assertEqual(details["published_date"], "2026-08-05")
        self.assertIn("Secret #1", details["description"])
        self.assertEqual([chapter["start_seconds"] for chapter in details["chapters"]], [0, 55, 124])

    def test_single_or_missing_chapters_are_ignored(self) -> None:
        self.assertEqual(chapters_from_ytdlp({}, 100), [])
        self.assertEqual(chapters_from_ytdlp({"chapters": YTDLP_INFO["chapters"][:1]}, 100), [])

    def test_snap_only_within_tolerance(self) -> None:
        self.assertEqual(snap_seconds(61, [0, 55, 124]), 55)
        self.assertEqual(snap_seconds(300, [0, 55, 124]), 300)

    def test_key_points_snap_to_chapter_starts(self) -> None:
        raw = ("summary", [{"title": "A", "description": "", "timestamp_seconds": 60}], [], "Neutral", "m")
        with patch.object(processing, "_summarize_transcript_raw", return_value=raw):
            _, points, *_ = processing._summarize_transcript(
                "text", "youtube", chapters=chapters_from_ytdlp(YTDLP_INFO, 487)
            )
        self.assertEqual(points[0]["timestamp_seconds"], 55)

    def test_sections_snap_to_chapter_boundaries(self) -> None:
        timeline = [{"title": "Part", "start_seconds": 3, "end_seconds": 120, "bullets": ["x"]}]
        analysis._snap_sections_to_chapters(timeline, chapters_from_ytdlp(YTDLP_INFO, 487))
        self.assertEqual((timeline[0]["start_seconds"], timeline[0]["end_seconds"]), (0, 124))


if __name__ == "__main__":
    unittest.main()
