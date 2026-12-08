"use client";

import { useState } from "react";

import { DragHandle } from "@/components/insights/DragHandle";
import type { JobClip } from "@/types/job";

export const CLIP_NOTES_MAX = 1000;

function Icon({ name, className = "" }: { name: string; className?: string }) {
  return (
    <span className={`material-symbols-outlined ${className}`} aria-hidden="true">
      {name}
    </span>
  );
}

function clock(totalSeconds: number): string {
  const safe = Math.max(0, Math.round(totalSeconds));
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const seconds = String(safe % 60).padStart(2, "0");
  return hours ? `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${seconds}` : `${String(minutes).padStart(2, "0")}:${seconds}`;
}

/** Saved clips with expandable notes. Owners on Solo Pro can add or edit notes in place. */
export function ClipList({
  clips,
  isOwner,
  isPro,
  onSeek,
  onRemove,
  onSaveNotes,
  onContextDragStart,
}: {
  clips: JobClip[];
  isOwner: boolean;
  isPro: boolean;
  onSeek: (seconds: number) => void;
  onRemove: (clipId: string) => void;
  onSaveNotes: (clipId: string, notes: string) => Promise<void>;
  /** Called when a clip's handle starts dragging toward Ask this video (opens the panel). */
  onContextDragStart: () => void;
}) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  if (!clips.length) return <p className="text-xs text-core-on-surface-variant">No clips saved yet.</p>;

  function toggle(clipId: string) {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(clipId)) next.delete(clipId);
      else next.add(clipId);
      return next;
    });
  }

  function startEdit(clip: JobClip) {
    setEditingId(clip.clip_id);
    setDraft(clip.notes ?? "");
    setEditError(null);
  }

  async function saveEdit(clipId: string) {
    setSaving(true);
    setEditError(null);
    try {
      await onSaveNotes(clipId, draft);
      setEditingId(null);
      setExpanded((current) => new Set(current).add(clipId));
    } catch (error) {
      setEditError(error instanceof Error ? error.message : "Could not save notes.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <ul className="space-y-1">
      {clips.map((clip) => {
        const isMoment = clip.end_seconds === clip.start_seconds;
        const open = expanded.has(clip.clip_id);
        const editing = editingId === clip.clip_id;
        return (
          <li key={clip.clip_id} data-drag-card className="rounded-lg bg-core-surface-container-low px-3 py-2 text-xs">
            <div className="flex items-center gap-2">
              <DragHandle
                context={{
                  context_id: "saved-clips",
                  label: "Saved clips",
                  // Time, title and the clip's notes, so the chat knows exactly which moment and why it matters.
                  selected_text: `[${isMoment ? clock(clip.start_seconds) : `${clock(clip.start_seconds)}–${clock(clip.end_seconds)}`}] ${clip.title}${clip.notes ? `: ${clip.notes}` : ""}`.slice(0, 1200),
                }}
                onDragStart={onContextDragStart}
              />
              <button
                type="button"
                onClick={() => onSeek(clip.start_seconds)}
                className="min-w-0 flex-1 truncate text-left font-semibold text-core-primary"
                title={`Play from ${clock(clip.start_seconds)}`}
              >
                <span className="inline-flex items-center gap-1">
                  {isMoment ? <Icon name="location_on" className="!text-[14px]" /> : null}
                  {isMoment ? clock(clip.start_seconds) : `${clock(clip.start_seconds)}–${clock(clip.end_seconds)}`} · {clip.title}
                </span>
              </button>
              {clip.notes ? (
                <button
                  type="button"
                  onClick={() => toggle(clip.clip_id)}
                  aria-expanded={open}
                  aria-label={open ? `Hide notes for ${clip.title}` : `Show notes for ${clip.title}`}
                  title={open ? "Hide notes" : "Show notes"}
                  className="flex items-center gap-0.5 rounded-md px-1.5 py-0.5 text-core-on-surface-variant hover:bg-core-surface-container-high hover:text-core-primary"
                >
                  <Icon name="sticky_note_2" className="!text-[15px]" />
                  <Icon name="expand_more" className={`!text-[15px] transition-transform ${open ? "rotate-180" : ""}`} />
                </button>
              ) : null}
              {isOwner && isPro && !editing ? (
                <button
                  type="button"
                  onClick={() => startEdit(clip)}
                  aria-label={clip.notes ? `Edit notes for ${clip.title}` : `Add notes to ${clip.title}`}
                  title={clip.notes ? "Edit notes" : "Add notes"}
                  className="flex items-center rounded-md px-1.5 py-0.5 text-core-on-surface-variant hover:bg-core-surface-container-high hover:text-core-primary"
                >
                  <Icon name={clip.notes ? "edit_note" : "note_add"} className="!text-[16px]" />
                </button>
              ) : null}
              {isOwner ? (
                <button type="button" onClick={() => onRemove(clip.clip_id)} aria-label={`Remove ${clip.title}`} className="font-semibold text-core-error">
                  Remove
                </button>
              ) : null}
            </div>

            {editing ? (
              <div className="mt-2 space-y-1.5">
                <textarea
                  value={draft}
                  onChange={(event) => setDraft(event.target.value.slice(0, CLIP_NOTES_MAX))}
                  rows={3}
                  autoFocus
                  placeholder="Notes about this moment…"
                  aria-label={`Notes for ${clip.title}`}
                  className="w-full resize-y rounded-lg border border-core-outline-variant/40 bg-core-surface-container-lowest px-3 py-2 text-[13px] text-core-on-surface"
                />
                <div className="flex items-center justify-between gap-2">
                  <span className="font-jetbrains-mono text-[10px] text-core-outline">{draft.length}/{CLIP_NOTES_MAX}</span>
                  <div className="flex gap-2">
                    <button type="button" onClick={() => setEditingId(null)} className="rounded-lg px-2.5 py-1 font-semibold">
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={() => void saveEdit(clip.clip_id)}
                      disabled={saving}
                      className="rounded-lg bg-core-primary px-2.5 py-1 font-semibold text-core-on-primary disabled:opacity-50"
                    >
                      {saving ? "Saving…" : "Save notes"}
                    </button>
                  </div>
                </div>
                {editError ? <p role="alert" className="text-core-error">{editError}</p> : null}
              </div>
            ) : open && clip.notes ? (
              <p className="mt-2 whitespace-pre-line break-words rounded-md border-l-2 border-core-primary/50 bg-core-surface-container-lowest px-3 py-2 text-[13px] leading-relaxed text-core-on-surface-variant">
                {clip.notes}
              </p>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
