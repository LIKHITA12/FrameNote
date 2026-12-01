"""Voice diarization: who speaks when, via Gemini listening to the recording.

The transcript itself still comes from the normal transcription step. Gemini is asked only for
speaker *turns* (the moment each speaker starts talking) plus names when the recording, title,
channel or description make them clear. Those turns are then laid over the transcript segments
to label each line and compute talk time. Every failure degrades to "no speakers" and never
breaks the pipeline.
"""

import json
import logging
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import object_session

from app.core.config import settings
from app.models.job import Job

logger = logging.getLogger("framenote.diarization")

_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_SPEAKERS = 12

_PROMPT = (
    "You listen to a recording and work out who is speaking when (speaker diarization). "
    "Return JSON only, with exactly this shape:\n"
    '{"speakers": [{"id": "S1", "name": string or null}], "turns": [{"start_seconds": integer, "speaker": "S1"}]}\n'
    "Rules: tell speakers apart by their voices. Add a turn every time a different person starts talking, "
    "in time order, with the second they start. Ignore background music and very short interjections. "
    "Fill \"name\" only when it is clear: the person says their name, someone addresses them by name, or the "
    "video details below name them (for a single-presenter video, the channel owner is the presenter). "
    "Otherwise use null. Never invent names."
)


def diarization_enabled(job: Job, duration_seconds: int | None) -> bool:
    """On when configured, within the length cap, and the owner hasn't switched Smart diarization off."""
    if not (settings.diarization_enabled and settings.gemini_api_key):
        return False
    if duration_seconds and duration_seconds > settings.diarization_max_seconds:
        return False
    db = object_session(job)
    if db is None:
        return True
    from app.models.user_settings import UserSettings

    row = db.query(UserSettings).filter(UserSettings.user_id == job.owner_id).one_or_none()
    return row is None or bool(row.smart_diarization)


def diarize_youtube(video_id: str, details: str) -> dict[str, Any] | None:
    """Ask Gemini to diarize a YouTube video it fetches itself (no download on our side)."""
    body = {
        "contents": [{
            "parts": [
                {"file_data": {"file_uri": f"https://www.youtube.com/watch?v={video_id}"}},
                {"text": f"{_PROMPT}\n\n{details}"},
            ]
        }],
        # Low resolution: only the audio matters, and it costs far fewer tokens.
        "generationConfig": {
            "mediaResolution": "MEDIA_RESOLUTION_LOW",
            "responseMimeType": "application/json",
            "maxOutputTokens": 16384,
        },
    }
    try:
        response = httpx.post(
            _GEMINI_URL.format(model=settings.gemini_model),
            headers={"x-goog-api-key": settings.gemini_api_key},
            json=body,
            timeout=settings.youtube_gemini_timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        text = "".join(str(part.get("text") or "") for part in payload["candidates"][0]["content"]["parts"])
    except Exception as exc:
        reason = f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__
        logger.warning("Gemini diarization failed for YouTube video %s (%s)", video_id, reason)
        return None
    return _parse(text)


def diarize_audio_file(audio_path: Path, details: str) -> dict[str, Any] | None:
    """Ask Gemini to diarize an uploaded recording's extracted audio."""
    try:
        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)
        uploaded = genai.upload_file(str(audio_path))
        model = genai.GenerativeModel(settings.gemini_model)
        response = model.generate_content(
            [uploaded, f"{_PROMPT}\n\n{details}"],
            generation_config={"response_mime_type": "application/json"},
        )
        text = getattr(response, "text", "") or ""
    except Exception as exc:
        logger.warning("Gemini diarization failed for uploaded audio (%s)", type(exc).__name__)
        return None
    return _parse(text)


def merge_participants(
    analysis: dict[str, Any] | None,
    named_speakers: list[str],
    speaker_count: int,
    source_info: dict[str, Any] | None,
) -> None:
    """Fill analysis.participants from diarization names, else the channel, when nothing better was found.

    Names read off the screen or heard in the conversation (set by services/analysis) always win.
    """
    if not analysis:
        return
    current = analysis.get("participants") or {}
    if current.get("names"):
        if speaker_count and not current.get("count"):
            current["count"] = speaker_count
        return
    if named_speakers:
        analysis["participants"] = {
            "names": named_speakers,
            "count": max(speaker_count, len(named_speakers)),
            "source": "voices in the recording, named from the video details",
        }
        return
    channel = (source_info or {}).get("channel")
    if channel:
        analysis["participants"] = {
            "names": [channel],
            "count": max(speaker_count, 1),
            "source": "the video's channel",
        }
    elif speaker_count:
        analysis["participants"] = {"names": [], "count": speaker_count, "source": "distinct voices in the recording"}


def video_details(title: str | None, source_info: dict[str, Any] | None) -> str:
    """The title/channel/description block that lets Gemini name speakers."""
    info = source_info or {}
    lines = ["Video details (may be empty):"]
    if title:
        lines.append(f"Title: {title}")
    if info.get("channel"):
        lines.append(f"Channel: {info['channel']}")
    if info.get("description"):
        lines.append(f"Description: {str(info['description'])[:1500]}")
    return "\n".join(lines)


def _parse(text: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        logger.warning("Gemini diarization returned non-JSON output")
        return None
    if not isinstance(parsed, dict):
        return None

    names: dict[str, str | None] = {}
    for raw in parsed.get("speakers") or []:
        if isinstance(raw, dict) and raw.get("id"):
            name = " ".join(str(raw.get("name") or "").split())[:80] or None
            names[str(raw["id"])] = name

    turns: list[dict[str, Any]] = []
    for raw in parsed.get("turns") or []:
        if not isinstance(raw, dict) or not raw.get("speaker"):
            continue
        try:
            start = max(0, int(raw.get("start_seconds") or 0))
        except (TypeError, ValueError):
            continue
        turns.append({"start_seconds": start, "speaker": str(raw["speaker"])})
    turns.sort(key=lambda turn: turn["start_seconds"])
    if not turns:
        return None
    return {"names": names, "turns": turns}


def apply_diarization(
    segments: list[dict[str, Any]], diarization: dict[str, Any] | None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Label each transcript segment with its speaker and compute talk time.

    Returns (labelled segments, speaker_airtime, named speakers). Segments keep their text; the
    speaker goes in the "speaker" field. With no usable diarization the input comes back unchanged.
    """
    if not diarization or not segments:
        return segments, [], []

    names: dict[str, str | None] = diarization["names"]
    turns: list[dict[str, Any]] = diarization["turns"]
    ids_in_order: list[str] = []
    for turn in turns:
        if turn["speaker"] not in ids_in_order:
            ids_in_order.append(turn["speaker"])
    ids_in_order = ids_in_order[:MAX_SPEAKERS]
    labels = {
        speaker_id: names.get(speaker_id) or f"Speaker {index}"
        for index, speaker_id in enumerate(ids_in_order, start=1)
    }

    labelled: list[dict[str, Any]] = []
    airtime: dict[str, float] = {}
    turn_starts: dict[str, list[int]] = {}
    previous: str | None = None
    turn_index = 0
    for position, segment in enumerate(segments):
        start = float(segment.get("start") or 0)
        end = max(start, float(segment.get("end") or start))
        middle = (start + end) / 2
        # Auto-captions overlap; count talk time only until the next line starts so nothing is counted twice.
        if position + 1 < len(segments):
            end = max(start, min(end, float(segments[position + 1].get("start") or end)))
        while turn_index + 1 < len(turns) and turns[turn_index + 1]["start_seconds"] <= middle:
            turn_index += 1
        # Lines before the first detected turn belong to whoever speaks first.
        speaker_id = turns[turn_index]["speaker"]
        label = labels.get(speaker_id)
        labelled.append({**segment, "speaker": label} if label else dict(segment))
        if not label:
            continue
        airtime[label] = airtime.get(label, 0.0) + (end - start)
        if label != previous:
            turn_starts.setdefault(label, []).append(round(start))
        previous = label

    total = sum(airtime.values()) or 1.0
    speaker_airtime = [
        {
            "speaker": label,
            "seconds": round(seconds),
            "percent": round(seconds / total * 100, 1),
            "turns": len(turn_starts.get(label, [])),
            "turn_start_seconds": turn_starts.get(label, [])[:200],
        }
        for label, seconds in sorted(airtime.items(), key=lambda item: item[1], reverse=True)
    ]
    named = [label for speaker_id, label in labels.items() if names.get(speaker_id)]
    return labelled, speaker_airtime, named
