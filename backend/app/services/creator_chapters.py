"""Chapters a video's creator published (e.g. YouTube description timestamps).

They are exact, so when a video has them the AI is told about them and its key-moment and
chapter times are snapped onto them. Videos without chapters are unaffected.
"""

from typing import Any

# How far (seconds) an AI time may be from a creator chapter boundary and still snap to it.
SNAP_TOLERANCE_SECONDS = 45
MAX_CHAPTERS = 50


def chapters_from_ytdlp(info: dict[str, Any], duration_seconds: int | None) -> list[dict[str, Any]]:
    """yt-dlp's parsed chapters as [{title, start_seconds, end_seconds}], or [] if fewer than 2."""
    raw = info.get("chapters")
    if not isinstance(raw, list):
        return []
    chapters: list[dict[str, Any]] = []
    for item in raw[:MAX_CHAPTERS]:
        if not isinstance(item, dict):
            continue
        title = " ".join(str(item.get("title") or "").split())[:200]
        try:
            start = max(0, int(float(item.get("start_time") or 0)))
            end = int(float(item.get("end_time") or 0))
        except (TypeError, ValueError):
            continue
        if not title:
            continue
        if duration_seconds:
            start = min(start, duration_seconds)
            end = min(end, duration_seconds) if end else duration_seconds
        chapters.append({"title": title, "start_seconds": start, "end_seconds": max(start, end)})
    chapters.sort(key=lambda chapter: chapter["start_seconds"])
    return chapters if len(chapters) >= 2 else []


def chapters_prompt_block(chapters: list[dict[str, Any]]) -> str:
    """Lines appended to the summary model's input so it can align key moments with them."""
    lines = [f"[{chapter['start_seconds']}s] {chapter['title']}" for chapter in chapters]
    return "Creator chapters (exact start times published with the video):\n" + "\n".join(lines)


def snap_seconds(seconds: int, targets: list[int], tolerance: int = SNAP_TOLERANCE_SECONDS) -> int:
    """Move seconds onto the nearest target if one is within tolerance; otherwise leave it."""
    if not targets:
        return seconds
    nearest = min(targets, key=lambda target: abs(target - seconds))
    return nearest if abs(nearest - seconds) <= tolerance else seconds


def chapter_starts(chapters: list[dict[str, Any]]) -> list[int]:
    return [int(chapter["start_seconds"]) for chapter in chapters]


def chapter_boundaries(chapters: list[dict[str, Any]]) -> list[int]:
    """Every start plus the final end, for snapping a section's end time."""
    points = chapter_starts(chapters)
    if chapters:
        points.append(int(chapters[-1]["end_seconds"]))
    return sorted(set(points))
