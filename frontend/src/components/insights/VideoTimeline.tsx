"use client";

import type { JobClip, KeyPoint } from "@/types/job";

function Icon({ name, className = "" }: { name: string; className?: string }) {
  return (
    <span className={`material-symbols-outlined ${className}`} aria-hidden="true">
      {name}
    </span>
  );
}

/** Hover text for a clip marker: time, title and the first line of its notes. */
function clipTooltip(clip: JobClip, time: string): string {
  const note = (clip.notes ?? "").split("\n")[0].trim();
  return note ? `${time} · ${clip.title}\n${note.length > 120 ? `${note.slice(0, 117)}…` : note}` : `${time} · ${clip.title}`;
}

function clock(totalSeconds: number): string {
  const safe = Math.max(0, Math.round(totalSeconds));
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const seconds = String(safe % 60).padStart(2, "0");
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${seconds}` : `${minutes}:${seconds}`;
}

/**
 * FrameNote's own timeline under the video. YouTube's player runs in a cross-origin frame, so its red
 * bar can't be marked; this strip shows saved clips (bars for ranges, pins for single moments), key
 * moments (dots) and where playback is, and clicking anywhere seeks the video.
 */
export function VideoTimeline({
  duration,
  current,
  clips,
  keyPoints,
  onSeek,
}: {
  duration: number;
  current: number;
  clips: JobClip[];
  keyPoints: KeyPoint[];
  onSeek: (seconds: number) => void;
}) {
  if (!duration || duration <= 0) return null;
  const percent = (seconds: number) => `${Math.min(100, Math.max(0, (seconds / duration) * 100))}%`;

  return (
    <div className="px-4 pb-3 pt-3">
      <div className="mb-1.5 flex items-center justify-between text-[11px] font-semibold text-core-on-surface-variant">
        <span className="flex items-center gap-3">
          <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-core-outline" />Key moments</span>
          <span className="flex items-center gap-1"><Icon name="location_on" className="!text-[13px] text-core-primary" />Saved clips</span>
        </span>
        <span className="font-jetbrains-mono">{clock(current)} / {clock(duration)}</span>
      </div>
      <div
        className="group relative h-8 cursor-pointer"
        role="slider"
        aria-label="Video timeline"
        aria-valuemin={0}
        aria-valuemax={Math.round(duration)}
        aria-valuenow={Math.round(current)}
        aria-valuetext={clock(current)}
        tabIndex={0}
        onClick={(event) => {
          const rect = event.currentTarget.getBoundingClientRect();
          onSeek(Math.round(((event.clientX - rect.left) / rect.width) * duration));
        }}
        onKeyDown={(event) => {
          if (event.key === "ArrowRight") onSeek(Math.min(duration, Math.round(current) + 5));
          if (event.key === "ArrowLeft") onSeek(Math.max(0, Math.round(current) - 5));
        }}
      >
        {/* Track and played portion */}
        <div className="absolute inset-x-0 top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-core-surface-container-high" />
        <div className="absolute left-0 top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-core-primary/40" style={{ width: percent(current) }} />

        {/* Time-range clips */}
        {clips
          .filter((clip) => clip.end_seconds > clip.start_seconds)
          .map((clip) => (
            <button
              key={clip.clip_id}
              type="button"
              title={clipTooltip(clip, `${clock(clip.start_seconds)}–${clock(clip.end_seconds)}`)}
              aria-label={`Play clip ${clip.title} from ${clock(clip.start_seconds)}`}
              onClick={(event) => {
                event.stopPropagation();
                onSeek(clip.start_seconds);
              }}
              className="absolute top-1/2 h-3 -translate-y-1/2 rounded-full bg-core-primary/70 ring-2 ring-core-surface-container-lowest transition hover:bg-core-primary"
              style={{ left: percent(clip.start_seconds), width: `max(6px, calc(${percent(clip.end_seconds)} - ${percent(clip.start_seconds)}))` }}
            />
          ))}

        {/* Key moments */}
        {keyPoints.map((point) => (
          <button
            key={`kp-${point.timestamp_seconds}`}
            type="button"
            title={`${clock(point.timestamp_seconds)} · ${point.title}`}
            aria-label={`Key moment ${point.title} at ${clock(point.timestamp_seconds)}`}
            onClick={(event) => {
              event.stopPropagation();
              onSeek(point.timestamp_seconds);
            }}
            className="absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-core-surface-container-lowest bg-core-outline transition hover:scale-150 hover:bg-core-on-surface"
            style={{ left: percent(point.timestamp_seconds) }}
          />
        ))}

        {/* Single-moment clips */}
        {clips
          .filter((clip) => clip.end_seconds === clip.start_seconds)
          .map((clip) => (
            <button
              key={clip.clip_id}
              type="button"
              title={clipTooltip(clip, clock(clip.start_seconds))}
              aria-label={`Play bookmark ${clip.title} at ${clock(clip.start_seconds)}`}
              onClick={(event) => {
                event.stopPropagation();
                onSeek(clip.start_seconds);
              }}
              className="absolute bottom-1/2 -translate-x-1/2 text-core-primary drop-shadow transition hover:scale-125"
              style={{ left: percent(clip.start_seconds) }}
            >
              <Icon name="location_on" className="!text-[20px] [font-variation-settings:'FILL'_1]" />
            </button>
          ))}

        {/* Playhead */}
        <div
          className="pointer-events-none absolute top-0 h-full w-0.5 -translate-x-1/2 rounded-full bg-core-on-surface"
          style={{ left: percent(current) }}
        />
      </div>
    </div>
  );
}
