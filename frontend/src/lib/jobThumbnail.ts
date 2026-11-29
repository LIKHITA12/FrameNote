import { JobCreateResponse } from "@/types/job";

// Prefer a real extracted frame; fall back to the YouTube thumbnail for link-based jobs.
export function jobThumbnail(job: JobCreateResponse): string | null {
  const framePoint = job.key_points.find((point) => point.frame_image_url);
  if (framePoint?.frame_image_url) return framePoint.frame_image_url;
  if (job.youtube_video_id) return `https://img.youtube.com/vi/${job.youtube_video_id}/hqdefault.jpg`;
  return null;
}

// Short label for where a job's recording came from. "url" jobs are public links we only
// transcribed (no file of ours, no extracted frames), so they must not read as uploads.
export function jobSourceLabel(job: Pick<JobCreateResponse, "source_type">): string {
  if (job.source_type === "youtube") return "YouTube link";
  if (job.source_type === "url") return "Video link";
  return "Uploaded file";
}

// Material icon name matching jobSourceLabel.
export function jobSourceIcon(job: Pick<JobCreateResponse, "source_type">): string {
  if (job.source_type === "youtube") return "smart_display";
  if (job.source_type === "url") return "link";
  return "movie";
}

// Rough runtime for cards: "45 sec", "20 min", "1 hr", "1 hr 5 min".
export function formatRuntime(seconds?: number | null): string | null {
  if (!seconds || seconds <= 0) return null;
  if (seconds < 60) return `${Math.round(seconds)} sec`;
  const totalMinutes = Math.round(seconds / 60);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours === 0) return `${minutes} min`;
  return minutes ? `${hours} hr ${minutes} min` : `${hours} hr`;
}

// Human file size: "850 KB", "24.3 MB", "1.2 GB".
export function formatFileSize(bytes?: number | null): string | null {
  if (!bytes || bytes <= 0) return null;
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  const digits = unit >= 2 && value < 100 ? 1 : 0;
  return `${value.toFixed(digits)} ${units[unit]}`;
}
