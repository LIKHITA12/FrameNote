import json
import logging
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any, Callable

from openai import OpenAI

from app.core.config import settings
from app.models.job import Job
from app.services.analysis import build_detailed_analysis
from app.services.creator_chapters import chapter_starts, chapters_prompt_block, snap_seconds
from app.services import diarization
from app.services.storage import persist_processed_asset, resolve_uploaded_object_path

# Frames sampled purely so the analyzer can read the on-screen participant names.
PARTICIPANT_FRAME_RATIOS = (0.002, 0.02, 0.25, 0.55, 0.95)

OnStage = Callable[[int], None]
OnProgress = Callable[[str], None]
OnSummary = Callable[[dict[str, Any]], None]

logger = logging.getLogger("framenote.processing")


def analyse_transcript(
    transcript: str,
    segments: list[dict[str, Any]],
    source_type: str,
    duration_seconds: int | None,
    detailed: bool = True,
    participant_frames: list[Path] | None = None,
    on_summary_done: Callable[[], None] | None = None,
    on_progress: OnProgress | None = None,
    on_summary: OnSummary | None = None,
    chapters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Summary, key points, tags, sentiment and (when detailed) the full report analysis.

    Shared by the local-media pipeline below and the public-link pipeline in
    services/video_url.py. It never produces frame images: a caller whose source allows
    screenshots attaches them to the returned payload afterwards.
    """
    summary, key_points, tags, sentiment, summary_model = _summarize_transcript(
        transcript=transcript,
        source_type=source_type,
        on_progress=on_progress,
        segments=segments,
        duration_seconds=duration_seconds,
        chapters=chapters,
    )
    if on_summary:
        on_summary(
            {
                "summary": summary,
                "key_points": key_points,
                "tags": tags,
                "sentiment": sentiment,
                "summary_model": summary_model,
            }
        )
    if on_summary_done:
        on_summary_done()

    analysis = None
    if detailed:
        analysis = build_detailed_analysis(
            transcript=transcript,
            segments=segments,
            duration_seconds=duration_seconds,
            participant_frames=participant_frames or [],
            chapters=chapters,
        )

    return {
        "summary": summary,
        "key_points": _normalize_key_points(key_points=key_points, duration_seconds=duration_seconds),
        "tags": tags,
        "sentiment": sentiment,
        "analysis": analysis,
        "transcript": transcript,
        "segments": segments,
        "duration_seconds": duration_seconds,
        "summary_model": summary_model,
    }


def run_job_pipeline(
    job: Job,
    detailed: bool = True,
    on_stage: OnStage | None = None,
    on_progress: OnProgress | None = None,
    on_summary: OnSummary | None = None,
    on_duration: Callable[[int | None], None] | None = None,
) -> dict[str, Any]:
    """Transcribe and analyse a local/captioned source. With detailed=False only the short summary is produced.

    on_stage(n), when provided, is invoked as each of the 4 client-facing stages completes:
    1=audio extracted, 2=transcribed, 3=AI summarizing done, 4=formatted brief ready.
    """
    transcription_models: list[str] = []
    transcript, segments, media_path, duration_seconds, speaker_airtime = _build_transcript(
        job, on_stage=on_stage, on_duration=on_duration, on_model=transcription_models.append
    )

    named_speakers: list[str] = []
    if not speaker_airtime and diarization.diarization_enabled(job, duration_seconds):
        segments, speaker_airtime, named_speakers = _diarize(job, media_path, segments)

    participant_frames: list[Path] = []
    if detailed and media_path is not None:
        participant_frames = _extract_participant_frames(
            job_id=job.id, media_path=media_path, duration_seconds=duration_seconds
        )

    result = analyse_transcript(
        transcript=transcript,
        segments=segments,
        source_type=job.source_type,
        duration_seconds=duration_seconds,
        detailed=detailed,
        participant_frames=participant_frames,
        on_summary_done=(lambda: on_stage(3)) if on_stage else None,
        on_progress=on_progress,
        on_summary=on_summary,
    )
    result["speaker_airtime"] = speaker_airtime
    diarization.merge_participants(result.get("analysis"), named_speakers, len(speaker_airtime), None)
    result["transcription_model"] = transcription_models[-1] if transcription_models else None

    if job.source_type == "upload" and media_path is not None:
        result["key_points"] = _attach_upload_frames(
            job_id=job.id, media_path=media_path, key_points=result["key_points"]
        )
        if result["analysis"]:
            result["analysis"]["timeline"] = _attach_timeline_frames(
                job_id=job.id, media_path=media_path, sections=result["analysis"].get("timeline") or []
            )

    if on_stage:
        on_stage(4)

    return result


def _diarize(
    job: Job, media_path: Path | None, segments: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Who spoke when, for an upload (its audio) or a YouTube job (Gemini fetches the link)."""
    if not segments:
        return segments, [], []
    details = diarization.video_details(job.file_name, None)
    result = None
    if job.source_type == "youtube" and job.youtube_video_id:
        result = diarization.diarize_youtube(job.youtube_video_id, details)
    elif media_path is not None:
        try:
            audio_path = extract_audio_track(Path(media_path))
        except Exception as exc:
            logger.warning("Skipping diarization: audio extraction failed (%s)", exc)
            return segments, [], []
        try:
            result = diarization.diarize_audio_file(audio_path, details)
        finally:
            shutil.rmtree(audio_path.parent, ignore_errors=True)
    return diarization.apply_diarization(segments, result)


def _build_transcript(
    job: Job, on_stage: OnStage | None = None, on_duration: Callable[[int | None], None] | None = None,
    on_model: Callable[[str], None] | None = None,
) -> tuple[str, list[dict[str, Any]], Path | None, int | None, list[dict[str, Any]]]:
    if job.source_type == "youtube":
        if not job.youtube_video_id:
            raise ValueError("YouTube video id is missing")
        # No separate audio-extraction phase for captions-based sources.
        if on_stage:
            on_stage(1)
        if job.transcript_object_key:
            text, segments, _ = load_user_transcript(job)
            if on_model:
                on_model("User-provided transcript")
        else:
            from app.services.youtube_transcript import YOUTUBE_UNAVAILABLE_MESSAGE, transcribe_youtube

            try:
                text, segments = transcribe_youtube(job.youtube_video_id, on_model=on_model)
            except ValueError as exc:
                raise ValueError(YOUTUBE_UNAVAILABLE_MESSAGE) from exc
        if on_stage:
            on_stage(2)
        return text, segments, None, None, []

    if not job.upload_object_key:
        raise ValueError("upload_object_key is missing for upload job")

    local_path = resolve_uploaded_object_path(job.upload_object_key)
    duration = probe_duration_seconds(local_path)
    if on_duration:
        on_duration(duration)

    if job.transcript_object_key:
        # A user-supplied transcript file replaces audio transcription entirely.
        if on_stage:
            on_stage(1)
        text, segments, speaker_airtime = load_user_transcript(job)
        if on_model:
            on_model("User-provided transcript")
        if on_stage:
            on_stage(2)
        return text, segments, local_path, duration, speaker_airtime

    on_audio_extracted = (lambda: on_stage(1)) if on_stage else None
    text, segments = _transcribe_uploaded_media(local_path, on_audio_extracted=on_audio_extracted, on_model=on_model)
    if on_stage:
        on_stage(2)
    return text, segments, local_path, duration, []


def load_user_transcript(job: Job) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    from app.services.transcript_import import parse_transcript_file

    transcript_path = resolve_uploaded_object_path(job.transcript_object_key)
    parsed = parse_transcript_file(transcript_path, job.transcript_file_name or job.transcript_object_key)
    if not parsed.text.strip():
        raise ValueError("Uploaded transcript file did not contain any readable text")
    return parsed.text, parsed.segments, parsed.speaker_airtime


_CAPTION_LANGUAGES = ["en", "en-US", "en-GB", "en-IN"]


def get_youtube_captions(video_id: str) -> tuple[str, list[dict[str, Any]]]:
    """Read a YouTube video's published captions. Raises ValueError when none are usable.

    English is preferred; otherwise the first available track (manual or auto-generated) is used, since
    the summary model handles other languages. YouTube often blocks requests from cloud servers, so
    YOUTUBE_PROXY_URL routes these requests through a proxy when set.
    """
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        from youtube_transcript_api.proxies import GenericProxyConfig

        proxy = settings.youtube_proxy_url
        api = YouTubeTranscriptApi(
            proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy) if proxy else None
        )
        try:
            fetched = api.fetch(video_id, languages=_CAPTION_LANGUAGES)
        except Exception as english_exc:
            transcripts = list(api.list(video_id))
            if not transcripts:
                raise english_exc
            fetched = transcripts[0].fetch()
        transcript_items = fetched.to_raw_data()
    except Exception as exc:
        logger.warning("YouTube captions unavailable for %s: %s: %s", video_id, type(exc).__name__, str(exc)[:300])
        raise ValueError("Captions unavailable for this YouTube video") from exc

    lines = [str(item.get("text") or "").strip() for item in transcript_items]
    lines = [line for line in lines if line]
    merged = " ".join(lines).strip()
    if not merged:
        raise ValueError("Transcript is empty")

    segments = [
        {
            "start": float(item.get("start") or 0.0),
            "end": float(item.get("start") or 0.0) + float(item.get("duration") or 0.0),
            "text": str(item.get("text") or "").strip(),
        }
        for item in transcript_items
        if str(item.get("text") or "").strip()
    ]
    return merged, segments


def _transcribe_uploaded_media(
    local_path: Any, on_audio_extracted: Callable[[], None] | None = None,
    on_model: Callable[[str], None] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    logger.info("Extracting audio from %s", local_path)
    audio_path = extract_audio_track(Path(local_path))
    logger.info("Audio extraction completed: %s", audio_path)
    if on_audio_extracted:
        on_audio_extracted()
    return transcribe_audio_file(audio_path, on_model=on_model)


def transcribe_audio_file(audio_path: Path, on_model: Callable[[str], None] | None = None) -> tuple[str, list[dict[str, Any]]]:
    """Transcribe an already-extracted audio file: Groq, then local Whisper, then OpenAI, then Gemini.

    A provider that fails (rate limit, outage, network) falls through to the next one; if none
    succeeds the last provider error is raised rather than returning a placeholder.
    """
    last_error: Exception | None = None

    if settings.groq_api_key:
        try:
            logger.info("Attempting Groq transcription with model %s", settings.groq_transcription_model)
            client = OpenAI(api_key=settings.groq_api_key, base_url=settings.groq_base_url)
            result = _transcribe_with_whisper_api(client, settings.groq_transcription_model, audio_path)
            logger.info("Groq transcription completed with model %s", settings.groq_transcription_model)
            if on_model:
                on_model(f"Groq {settings.groq_transcription_model}")
            return result
        except Exception as exc:
            logger.warning("Groq transcription failed, trying fallback providers: %s", exc)
            last_error = exc

    local_result = _try_temp_local_whisper(audio_path)
    if local_result is not None:
        if on_model:
            on_model(f"Local Whisper ({os.getenv('TEMP_WHISPER_MODEL_SIZE', 'base')})")
        return local_result

    if settings.openai_api_key:
        try:
            client = OpenAI(api_key=settings.openai_api_key)
            result = _transcribe_with_whisper_api(client, settings.openai_transcription_model, audio_path)
            if on_model:
                on_model(settings.openai_transcription_model)
            return result
        except Exception as exc:
            logger.warning("OpenAI transcription failed, trying fallback providers: %s", exc)
            last_error = exc

    if settings.gemini_api_key:
        try:
            text = _transcribe_with_gemini(audio_path)
            if on_model:
                on_model(settings.gemini_model)
            return text, []
        except Exception as exc:
            logger.warning("Gemini transcription failed: %s", exc)
            last_error = exc

    if last_error is not None:
        raise ValueError(f"All transcription providers failed: {last_error}") from last_error
    if settings.environment == "production":
        raise ValueError("No transcription provider is configured")
    if on_model:
        on_model("Placeholder transcript")
    return ("No AI key is configured, so this is a placeholder transcript for local development.", [])


def _try_temp_local_whisper(audio_path: Path) -> tuple[str, list[dict[str, Any]]] | None:
    """Optional offline path; delete app/services/temp_local_whisper.py to fully remove it."""
    if not settings.local_whisper_enabled:
        return None
    try:
        from app.services.temp_local_whisper import transcribe_locally_with_segments
    except ImportError:
        return None
    return transcribe_locally_with_segments(audio_path)


# Groq (free tier) and OpenAI both reject audio uploads over 25 MB, so larger files are split.
WHISPER_API_MAX_BYTES = 24 * 1024 * 1024
WHISPER_API_CHUNK_SECONDS = 20 * 60


def _transcribe_with_whisper_api(client: OpenAI, model: str, audio_path: Path) -> tuple[str, list[dict[str, Any]]]:
    if audio_path.stat().st_size <= WHISPER_API_MAX_BYTES:
        return _transcribe_whisper_api_file(client, model, audio_path, offset_seconds=0.0)

    texts: list[str] = []
    segments: list[dict[str, Any]] = []
    for index, chunk_path in enumerate(_split_audio(audio_path, WHISPER_API_CHUNK_SECONDS)):
        text, chunk_segments = _transcribe_whisper_api_file(
            client, model, chunk_path, offset_seconds=float(index * WHISPER_API_CHUNK_SECONDS)
        )
        texts.append(text)
        segments.extend(chunk_segments)
    text = " ".join(part for part in texts if part).strip()
    if not text:
        raise ValueError("Transcription returned empty output")
    return text, segments


def _transcribe_whisper_api_file(
    client: OpenAI, model: str, audio_path: Path, offset_seconds: float
) -> tuple[str, list[dict[str, Any]]]:
    with open(audio_path, "rb") as media_file:
        transcript = client.audio.transcriptions.create(model=model, file=media_file, response_format="verbose_json")
    text = str(getattr(transcript, "text", "") or "").strip()
    if not text and offset_seconds == 0.0:
        raise ValueError("Transcription returned empty output")
    segments = []
    for segment in getattr(transcript, "segments", None) or []:
        segment_text = str(_field(segment, "text") or "").strip()
        if segment_text:
            segments.append(
                {
                    "start": float(_field(segment, "start") or 0.0) + offset_seconds,
                    "end": float(_field(segment, "end") or 0.0) + offset_seconds,
                    "text": segment_text,
                }
            )
    return text, segments


def _field(item: Any, key: str) -> Any:
    # The OpenAI SDK returns objects, but extra fields from OpenAI-compatible APIs (Groq) can be plain dicts.
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


def _split_audio(audio_path: Path, chunk_seconds: int) -> list[Path]:
    chunk_dir = Path(tempfile.mkdtemp(prefix="framenote-audio-chunks-", dir=audio_path.parent))
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(audio_path),
        "-f",
        "segment",
        "-segment_time",
        str(chunk_seconds),
        "-c",
        "copy",
        str(chunk_dir / "chunk-%04d.mp3"),
    ]
    _run_command(command=command, error_message="Failed to split audio for transcription")
    chunks = sorted(chunk_dir.glob("chunk-*.mp3"))
    if not chunks:
        raise ValueError("Failed to split audio for transcription: no chunks produced")
    return chunks


def _transcribe_with_gemini(audio_path: Path) -> str:
    import google.generativeai as genai

    genai.configure(api_key=settings.gemini_api_key)
    uploaded_file = genai.upload_file(str(audio_path))
    model = genai.GenerativeModel(settings.gemini_model)
    response = model.generate_content(
        [uploaded_file, "Transcribe this audio verbatim. Return only the transcript text, no commentary."]
    )
    text = (getattr(response, "text", "") or "").strip()
    if not text:
        raise ValueError("Gemini transcription returned empty output")
    return text


_SUMMARY_PROMPT = (
    "You are a video analysis assistant. Return JSON with this exact shape: "
    "{\"summary\": string, \"key_points\": [{\"title\": string, \"description\": string, "
    "\"timestamp_seconds\": integer}], \"tags\": [string], \"sentiment\": string}. "
    "Use at least 3 and up to {KEY_POINT_COUNT} concise key points: one for each distinct topic, tip, or moment "
    "worth jumping to, spread across the whole recording in the order they happen. Do not pad with repeats. "
    "Transcript lines start with the time in seconds, like \"[95s]\": set each key point's timestamp_seconds to the "
    "time of the line where that point is actually discussed. Only if the transcript has no times, estimate "
    "plausible timestamps in seconds. "
    "If creator chapters are listed before the transcript, make one key point per chapter (a pure intro or "
    "outro may be skipped) and use that chapter's start time. Do not copy chapter titles: each title must name "
    "what is actually said, e.g. \"Daily vitamin C\" rather than \"Secret #1: The Daily Ritual You're Skipping\". "
    "\"tags\" is exactly 3 short badge labels (1-3 words each, Title Case, no punctuation) describing the "
    "content, in this order: "
    "(1) the format of the recording, e.g. \"Teams Meeting\", \"Product Demo\", \"Tutorial\", \"Interview\", "
    "\"Webinar\", \"Lecture\", \"Screen Recording\"; "
    "(2) the main product, project, or team the video is about, using the actual name said in the transcript "
    "(e.g. \"Sage\", \"Billing Platform\"); "
    "(3) the main theme or activity discussed, e.g. \"Onboarding\", \"Roadmap Review\", \"Troubleshooting\", "
    "\"AI Governance\". "
    "Never output generic labels like \"Video\", \"Upload\", \"Recording\", or \"Meeting\" on their own, and only "
    "use what is actually said in the transcript. "
    "\"sentiment\" is exactly one of \"Positive\", \"Neutral\", or \"Negative\", describing the overall tone/mood "
    "of the people speaking (e.g. enthusiastic and upbeat vs. frustrated or critical vs. matter-of-fact)."
)

_VALID_SENTIMENTS = {"Positive", "Neutral", "Negative"}


def _clean_sentiment(raw_sentiment: Any) -> str:
    text = str(raw_sentiment or "").strip().title()
    return text if text in _VALID_SENTIMENTS else "Neutral"


# First badge on every job, naming where the recording came from.
_SOURCE_TAGS = {"upload": "Upload", "youtube": "YouTube", "url": "Video Link"}


def _source_tag(source_type: str) -> str:
    return _SOURCE_TAGS.get(source_type, "Video Link")


def _merge_tags(source_type: str, content_tags: list[str]) -> list[str]:
    merged = [_source_tag(source_type)]
    for tag in content_tags:
        if tag.casefold() not in {existing.casefold() for existing in merged}:
            merged.append(tag)
    return merged[:4]


# How much transcript the summary step may read. Long recordings are thinned evenly (see
# _summary_input) rather than cut off, so key moments can come from the whole video.
_SUMMARY_INPUT_CHARS = 40000
_SUMMARY_LINE_SECONDS = 15
_MAX_KEY_POINTS = 20


def _key_point_count(duration_seconds: int | None) -> int:
    """Upper bound on key moments, the same for every plan: about one per minute for the first
    10 minutes, then one per 2 minutes; at least 3, at most 20. The prompt says "up to", so a
    video with fewer distinct topics gets fewer moments rather than padding."""
    if not duration_seconds:
        return 3
    if duration_seconds <= 600:
        count = math.ceil(duration_seconds / 60)
    else:
        count = 10 + math.ceil((duration_seconds - 600) / 120)
    return max(3, min(_MAX_KEY_POINTS, count))


def _summary_prompt(duration_seconds: int | None) -> str:
    return _SUMMARY_PROMPT.replace("{KEY_POINT_COUNT}", str(_key_point_count(duration_seconds)))


def _summary_input(transcript: str, segments: list[dict[str, Any]] | None) -> str:
    """Transcript for the summary model, with "[95s]" times so key moments land where they are said.

    Segments are merged into ~15s lines. If that is still over budget, every line is trimmed by
    the same share, so the model sees the whole recording instead of only its opening.
    """
    lines: list[tuple[int, str]] = []
    for segment in segments or []:
        text = " ".join(str(segment.get("text") or "").split())
        if not text:
            continue
        start = max(0, int(segment.get("start") or 0))
        if lines and start - lines[-1][0] < _SUMMARY_LINE_SECONDS:
            lines[-1] = (lines[-1][0], f"{lines[-1][1]} {text}")
        else:
            lines.append((start, text))
    if not lines:
        return transcript[:_SUMMARY_INPUT_CHARS]

    total = sum(len(text) + 8 for _, text in lines)
    if total > _SUMMARY_INPUT_CHARS:
        keep = max(40, _SUMMARY_INPUT_CHARS // len(lines) - 8)
        lines = [(start, text if len(text) <= keep else text[:keep].rsplit(" ", 1)[0] + "…") for start, text in lines]
    return "\n".join(f"[{start}s] {text}" for start, text in lines)[:_SUMMARY_INPUT_CHARS]


def _summarize_transcript(
    transcript: str,
    source_type: str,
    on_progress: OnProgress | None = None,
    segments: list[dict[str, Any]] | None = None,
    duration_seconds: int | None = None,
    chapters: list[dict[str, Any]] | None = None,
) -> tuple[str, list[dict[str, Any]], list[str], str, str]:
    summary, key_points, tags, sentiment, model = _summarize_transcript_raw(
        transcript, source_type, on_progress, segments, duration_seconds, chapters
    )
    starts = chapter_starts(chapters or [])
    if starts:
        # Creator chapters are exact; pull near-miss AI times onto them.
        for point in key_points:
            point["timestamp_seconds"] = snap_seconds(int(point["timestamp_seconds"]), starts)
    return summary, key_points, tags, sentiment, model


def _summarize_transcript_raw(
    transcript: str,
    source_type: str,
    on_progress: OnProgress | None,
    segments: list[dict[str, Any]] | None,
    duration_seconds: int | None,
    chapters: list[dict[str, Any]] | None,
) -> tuple[str, list[dict[str, Any]], list[str], str, str]:
    prompt = _summary_prompt(duration_seconds)
    model_input = _summary_input(transcript, segments)
    if chapters:
        model_input = f"{chapters_prompt_block(chapters)}\n\nTranscript:\n{model_input}"
    content = _try_temp_azure_summary(model_input, prompt)
    if content is not None:
        deployment = (
            os.getenv("LLM_DEPLOYMENT_NAME")
            or os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME")
            or os.getenv("AZURE_OPENAI_DEPLOYMENT")
            or os.getenv("AZURE_OPENAI_LLM_DEPLOYMENT")
            or os.getenv("AZURE_OPENAI_MODEL")
        )
        return (*_parse_summary_json(content=content, transcript=transcript, source_type=source_type), deployment or "Azure OpenAI")

    if settings.gemini_api_key:
        if on_progress:
            on_progress(f"AI summarization started · Gemini {settings.gemini_model}")
        try:
            content = _summarize_with_gemini(model_input, prompt)
            model = settings.gemini_model
        except Exception as exc:
            if not settings.openai_api_key:
                raise
            logger.warning("Gemini summarization failed, trying OpenAI fallback: %s", exc)
            if on_progress:
                on_progress(f"Gemini failed; trying OpenAI {settings.openai_summary_model}")
            content = _summarize_with_openai(model_input, prompt)
            model = settings.openai_summary_model
    elif settings.openai_api_key:
        if on_progress:
            on_progress(f"AI summarization started · OpenAI {settings.openai_summary_model}")
        content = _summarize_with_openai(model_input, prompt)
        model = settings.openai_summary_model
    elif settings.environment == "production":
        raise ValueError("No summary provider is configured")
    else:
        return (*_fallback_summary(transcript=transcript, source_type=source_type), "Fallback summary")

    return (*_parse_summary_json(content=content, transcript=transcript, source_type=source_type), model)


def _try_temp_azure_summary(transcript: str, prompt: str = _SUMMARY_PROMPT) -> str | None:
    """Optional stopgap path; delete app/services/temp_azure_llm.py to fully remove it."""
    if not settings.temp_providers_enabled:
        return None
    try:
        from app.services.temp_azure_llm import summarize_with_temp_azure
    except ImportError:
        return None
    return summarize_with_temp_azure(transcript, prompt)


def _summarize_with_openai(transcript: str, prompt: str) -> str:
    client = OpenAI(api_key=settings.openai_api_key)
    response = client.chat.completions.create(
        model=settings.openai_summary_model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": transcript[:_SUMMARY_INPUT_CHARS]},
        ],
    )
    return response.choices[0].message.content or "{}"


def _summarize_with_gemini(transcript: str, prompt: str) -> str:
    import google.generativeai as genai

    genai.configure(api_key=settings.gemini_api_key)
    model = genai.GenerativeModel(settings.gemini_model)
    response = model.generate_content(
        f"{prompt}\n\nTranscript:\n{transcript[:_SUMMARY_INPUT_CHARS]}",
        generation_config={"response_mime_type": "application/json"},
    )
    return getattr(response, "text", None) or "{}"


def _parse_summary_json(
    content: str, transcript: str, source_type: str
) -> tuple[str, list[dict[str, Any]], list[str], str]:
    try:
        parsed = json.loads(content)
        summary = str(parsed.get("summary") or "Summary unavailable")
        raw_points = parsed.get("key_points") or []
        key_points = []
        for point in raw_points[:_MAX_KEY_POINTS]:
            key_points.append(
                {
                    "title": str(point.get("title") or "Key point"),
                    "description": str(point.get("description") or ""),
                    "timestamp_seconds": max(0, int(point.get("timestamp_seconds") or 0)),
                    "frame_image_url": "https://placehold.co/640x360/png" if source_type == "upload" else None,
                }
            )
        content_tags = _clean_tags(parsed.get("tags"))
        sentiment = _clean_sentiment(parsed.get("sentiment"))
        if not key_points:
            fallback_summary, fallback_points, fallback_tags, fallback_sentiment = _fallback_summary(
                transcript=transcript, source_type=source_type
            )
            return (
                fallback_summary,
                fallback_points,
                _merge_tags(source_type, content_tags) or fallback_tags,
                sentiment or fallback_sentiment,
            )
        return summary, key_points, _merge_tags(source_type, content_tags), sentiment
    except Exception:
        return _fallback_summary(transcript=transcript, source_type=source_type)


_GENERIC_TAGS = {"video", "upload", "uploaded video", "youtube", "youtube video", "recording", "meeting", "n/a"}

_TAGS_ONLY_PROMPT = (
    "You label already-summarized videos. Return JSON {\"tags\": [string]} with exactly 3 short badge labels "
    "(1-3 words each, Title Case, no punctuation) in this order: the format of the recording (e.g. "
    "\"Teams Meeting\", \"Product Demo\", \"Tutorial\"), the main product/project/team named in the notes, and the "
    "main theme discussed. Never output generic labels like \"Video\", \"Upload\", or \"Recording\" on their own, "
    "and only use what the notes actually say."
)


def generate_tags_from_notes(summary: str, key_points: list[dict[str, Any]], source_type: str) -> list[str]:
    """Derive badge tags from an already-stored summary (used to backfill older jobs)."""
    notes = summary.strip()
    for point in key_points:
        notes += f"\n- {point.get('title') or ''}: {point.get('description') or ''}"

    content = _try_temp_azure_tags(notes)
    if content is None and settings.openai_api_key:
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.chat.completions.create(
            model=settings.openai_summary_model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _TAGS_ONLY_PROMPT},
                {"role": "user", "content": notes[:8000]},
            ],
        )
        content = response.choices[0].message.content

    content_tags: list[str] = []
    if content:
        try:
            content_tags = _clean_tags(json.loads(content).get("tags"))
        except Exception:
            content_tags = []
    return _merge_tags(source_type, content_tags)


def _try_temp_azure_tags(notes: str) -> str | None:
    if not settings.temp_providers_enabled:
        return None
    try:
        from app.services.temp_azure_llm import chat_json_with_temp_azure
    except ImportError:
        return None
    return chat_json_with_temp_azure(system_prompt=_TAGS_ONLY_PROMPT, user_content=notes[:8000])


def _clean_tags(raw_tags: Any) -> list[str]:
    if not isinstance(raw_tags, list):
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for tag in raw_tags:
        text = " ".join(str(tag or "").split()).strip(" .,-")
        key = text.casefold()
        if not text or key in seen or key in _GENERIC_TAGS or len(text) > 28:
            continue
        seen.add(key)
        cleaned.append(text)
    return cleaned[:3]


def _normalize_key_points(key_points: list[dict[str, Any]], duration_seconds: int | None) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    max_timestamp = max(0, duration_seconds - 1) if duration_seconds else None

    for point in key_points:
        timestamp = max(0, int(point.get("timestamp_seconds") or 0))
        if max_timestamp is not None:
            timestamp = min(timestamp, max_timestamp)

        normalized.append(
            {
                "title": str(point.get("title") or "Key point"),
                "description": str(point.get("description") or ""),
                "timestamp_seconds": timestamp,
                "frame_image_url": point.get("frame_image_url"),
            }
        )
    return normalized


def _attach_upload_frames(job_id: str, media_path: Path, key_points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    frame_root = Path(settings.local_processed_dir) / "frames" / job_id
    frame_root.mkdir(parents=True, exist_ok=True)
    api_base = settings.public_api_base_url.rstrip("/")

    for index, point in enumerate(key_points):
        timestamp = int(point["timestamp_seconds"])
        frame_name = f"{index + 1:02d}-{timestamp}.jpg"
        frame_path = frame_root / frame_name
        try:
            _extract_frame_at_timestamp(media_path=media_path, timestamp_seconds=timestamp, output_path=frame_path)
            asset_key = f"frames/{job_id}/{frame_name}"
            persist_processed_asset(asset_key)
            point["frame_image_url"] = f"{api_base}{settings.api_v1_prefix}/assets/{asset_key}"
        except Exception:
            point["frame_image_url"] = None
    return key_points


def _attach_timeline_frames(
    job_id: str, media_path: Path, sections: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Grab one screenshot per timeline section so the PDF can show what was on screen."""
    frame_root = Path(settings.local_processed_dir) / "frames" / job_id
    frame_root.mkdir(parents=True, exist_ok=True)
    api_base = settings.public_api_base_url.rstrip("/")

    for index, section in enumerate(sections):
        start = int(section.get("start_seconds") or 0)
        end = int(section.get("end_seconds") or start)
        # A few seconds in, so we capture the slide/screen rather than a transition.
        timestamp = start + min(20, max(0, (end - start) // 4))
        section["frame_timestamp_seconds"] = timestamp
        frame_name = f"section-{index + 1:02d}-{timestamp}.jpg"
        frame_path = frame_root / frame_name
        try:
            _extract_frame_at_timestamp(media_path=media_path, timestamp_seconds=timestamp, output_path=frame_path)
            asset_key = f"frames/{job_id}/{frame_name}"
            persist_processed_asset(asset_key)
            section["frame_image_url"] = f"{api_base}{settings.api_v1_prefix}/assets/{asset_key}"
        except Exception:
            section["frame_image_url"] = None
    return sections


def _extract_participant_frames(
    job_id: str, media_path: Path, duration_seconds: int | None
) -> list[Path]:
    frame_root = Path(settings.local_processed_dir) / "frames" / job_id / "participants"
    frame_root.mkdir(parents=True, exist_ok=True)

    total = duration_seconds or 0
    frames: list[Path] = []
    for index, ratio in enumerate(PARTICIPANT_FRAME_RATIOS):
        timestamp = int(total * ratio) if total else index * 30
        frame_path = frame_root / f"people-{index + 1:02d}.jpg"
        try:
            _extract_frame_at_timestamp(media_path=media_path, timestamp_seconds=timestamp, output_path=frame_path)
            frames.append(frame_path)
        except Exception:
            continue
    return frames


def extract_audio_track(media_path: Path) -> Path:
    if shutil.which("ffmpeg") is None:
        raise ValueError("ffmpeg is not available in the runtime")

    temp_dir = Path(tempfile.mkdtemp(prefix="framenote-audio-"))
    output_path = temp_dir / "audio.mp3"
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(media_path),
        "-vn",
        # Mono 16 kHz 32 kbps keeps speech quality while fitting ~100 minutes under the 25 MB Whisper API limit.
        "-ac",
        "1",
        "-ar",
        "16000",
        "-b:a",
        "32k",
        "-acodec",
        "libmp3lame",
        str(output_path),
    ]
    logger.info("Starting ffmpeg audio extraction for %s", media_path)
    _run_command(command=command, error_message="Failed to extract audio from uploaded media")
    return output_path


def _extract_frame_at_timestamp(media_path: Path, timestamp_seconds: int, output_path: Path) -> None:
    if shutil.which("ffmpeg") is None:
        raise ValueError("ffmpeg is not available in the runtime")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-ss",
        str(timestamp_seconds),
        "-i",
        str(media_path),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(output_path),
    ]
    _run_command(command=command, error_message="Failed to extract frame image")


def probe_duration_seconds(media_path: Path) -> int | None:
    if shutil.which("ffprobe") is None:
        return None

    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    try:
        output = _run_command(command=command, error_message="Failed to inspect media duration")
        duration = float(output.strip())
        if duration <= 0:
            return None
        return int(duration)
    except Exception:
        return None


def _run_command(command: list[str], error_message: str) -> str:
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, check=False, timeout=settings.job_soft_time_limit_seconds
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"{error_message}: timed out") from exc
    if completed.returncode != 0:
        stderr = completed.stderr.strip()
        raise ValueError(f"{error_message}: {stderr or 'unknown error'}")
    return completed.stdout


def _fallback_summary(transcript: str, source_type: str) -> tuple[str, list[dict[str, Any]], list[str], str]:
    short = transcript.strip().replace("\n", " ")
    short = " ".join(short.split())
    summary = short[:260] + ("..." if len(short) > 260 else "")
    if not summary:
        summary = "No transcript content was produced."

    key_points = [
        {
            "title": "Opening context",
            "description": "Initial discussion and framing of the topic.",
            "timestamp_seconds": 20,
            "frame_image_url": "https://placehold.co/640x360/png" if source_type == "upload" else None,
        },
        {
            "title": "Core details",
            "description": "Primary explanation, decisions, or walkthrough content.",
            "timestamp_seconds": 90,
            "frame_image_url": "https://placehold.co/640x360/png" if source_type == "upload" else None,
        },
        {
            "title": "Outcome",
            "description": "Conclusions, action items, or final recap.",
            "timestamp_seconds": 160,
            "frame_image_url": "https://placehold.co/640x360/png" if source_type == "upload" else None,
        },
    ]
    return summary, key_points, [_source_tag(source_type)], "Neutral"