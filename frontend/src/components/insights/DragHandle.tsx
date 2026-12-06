"use client";

import { startContextDrag } from "@/lib/chatDrag";
import type { VideoChatContext } from "@/types/job";

/** Grab handle that drags an item onto the Ask this video panel as chat context. */
export function DragHandle({ context, onDragStart }: { context: VideoChatContext; onDragStart: () => void }) {
  return (
    <span
      draggable
      role="button"
      tabIndex={-1}
      aria-label="Drag into Ask this video"
      title="Drag into Ask this video"
      onClick={(event) => event.stopPropagation()}
      onDragStart={(event) => {
        startContextDrag(event, context);
        // Drag the whole item, not just the tiny handle.
        const card = event.currentTarget.closest<HTMLElement>("[data-drag-card]");
        if (card) event.dataTransfer.setDragImage(card, 24, 24);
        onDragStart();
      }}
      className="flex h-7 w-5 shrink-0 cursor-grab items-center justify-center rounded text-core-outline opacity-60 transition hover:bg-core-surface-container-high hover:text-core-primary hover:opacity-100 active:cursor-grabbing"
    >
      <span className="material-symbols-outlined !text-[18px]" aria-hidden="true">
        drag_indicator
      </span>
    </span>
  );
}
