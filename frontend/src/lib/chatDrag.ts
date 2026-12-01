import type { DragEvent } from "react";

import type { VideoChatContext } from "@/types/job";

// Drag a key moment, chapter or takeaway onto the Ask this video panel to attach it as context.
export const CHAT_CONTEXT_MIME = "application/x-framenote-chat-context";

export function startContextDrag(event: DragEvent, context: VideoChatContext): void {
  event.dataTransfer.effectAllowed = "copy";
  event.dataTransfer.setData(CHAT_CONTEXT_MIME, JSON.stringify(context));
  // Plain text too, so dropping into the question box or another app still carries something useful.
  event.dataTransfer.setData("text/plain", context.selected_text || context.label);
}

export function isContextDrag(event: DragEvent): boolean {
  return Array.from(event.dataTransfer.types).includes(CHAT_CONTEXT_MIME);
}

export function readContextDrop(event: DragEvent): VideoChatContext | null {
  try {
    const parsed = JSON.parse(event.dataTransfer.getData(CHAT_CONTEXT_MIME));
    if (parsed && typeof parsed.context_id === "string" && typeof parsed.label === "string") {
      return {
        context_id: parsed.context_id,
        label: parsed.label,
        selected_text: typeof parsed.selected_text === "string" ? parsed.selected_text.slice(0, 1200) : null,
      };
    }
  } catch {
    // Not one of ours.
  }
  return null;
}
