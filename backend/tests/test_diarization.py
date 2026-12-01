"""Voice diarization: Gemini speaker turns laid over transcript segments, plus speaker names."""

import json
import unittest
from unittest.mock import patch

from app.core.config import settings
from app.services import diarization

SEGMENTS = [
    {"start": 0, "end": 4, "text": "Welcome to the show."},
    {"start": 4, "end": 10, "text": "Thanks for having me."},
    {"start": 10, "end": 14, "text": "So, tell us about it."},
    {"start": 14, "end": 30, "text": "Well, it started years ago."},
]
GEMINI_JSON = json.dumps({
    "speakers": [{"id": "S1", "name": "Priya"}, {"id": "S2", "name": None}],
    "turns": [
        {"start_seconds": 0, "speaker": "S1"},
        {"start_seconds": 4, "speaker": "S2"},
        {"start_seconds": 10, "speaker": "S1"},
        {"start_seconds": 14, "speaker": "S2"},
    ],
})


class DiarizationTests(unittest.TestCase):
    def test_labels_segments_and_computes_airtime(self) -> None:
        labelled, airtime, named = diarization.apply_diarization(SEGMENTS, diarization._parse(GEMINI_JSON))
        self.assertEqual([segment["speaker"] for segment in labelled], ["Priya", "Speaker 2", "Priya", "Speaker 2"])
        self.assertEqual(labelled[0]["text"], "Welcome to the show.")
        by_speaker = {entry["speaker"]: entry for entry in airtime}
        self.assertEqual(by_speaker["Speaker 2"]["seconds"], 22)
        self.assertEqual(by_speaker["Priya"]["seconds"], 8)
        self.assertEqual(by_speaker["Priya"]["turns"], 2)
        self.assertEqual(by_speaker["Priya"]["turn_start_seconds"], [0, 10])
        self.assertEqual(named, ["Priya"])

    def test_overlapping_captions_are_not_double_counted(self) -> None:
        overlapping = [{"start": 0, "end": 6, "text": "a"}, {"start": 3, "end": 9, "text": "b"}]
        one_voice = diarization._parse(json.dumps({"speakers": [{"id": "S1"}], "turns": [{"start_seconds": 0, "speaker": "S1"}]}))
        _, airtime, _ = diarization.apply_diarization(overlapping, one_voice)
        self.assertEqual(airtime[0]["seconds"], 9)

    def test_bad_output_leaves_segments_untouched(self) -> None:
        self.assertIsNone(diarization._parse("not json"))
        self.assertIsNone(diarization._parse(json.dumps({"speakers": [], "turns": []})))
        labelled, airtime, named = diarization.apply_diarization(SEGMENTS, None)
        self.assertIs(labelled, SEGMENTS)
        self.assertEqual((airtime, named), ([], []))

    def test_participants_prefer_existing_then_named_then_channel(self) -> None:
        heard = {"participants": {"names": ["Sam"], "count": 0, "source": "names heard in the conversation"}}
        diarization.merge_participants(heard, ["Priya"], 2, {"channel": "Show"})
        self.assertEqual(heard["participants"]["names"], ["Sam"])
        self.assertEqual(heard["participants"]["count"], 2)

        named = {"participants": {"names": [], "count": 0}}
        diarization.merge_participants(named, ["Priya"], 2, {"channel": "Show"})
        self.assertEqual(named["participants"]["names"], ["Priya"])

        channel = {"participants": {"names": [], "count": 0}}
        diarization.merge_participants(channel, [], 1, {"channel": "Glow Ashley"})
        self.assertEqual(channel["participants"], {"names": ["Glow Ashley"], "count": 1, "source": "the video's channel"})

    def test_disabled_without_key_or_over_length(self) -> None:
        class FakeJob:
            owner_id = "u1"

        with patch.object(settings, "gemini_api_key", None):
            self.assertFalse(diarization.diarization_enabled(FakeJob(), 60))
        with patch.object(settings, "gemini_api_key", "k"), patch.object(settings, "diarization_max_seconds", 100):
            self.assertFalse(diarization.diarization_enabled(FakeJob(), 101))


if __name__ == "__main__":
    unittest.main()
