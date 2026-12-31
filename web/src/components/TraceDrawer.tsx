"use client";

import { useEffect, useRef } from "react";
import type { KeyboardEvent } from "react";

import type { TraceEvent } from "../types/WebBundle";

interface TraceDrawerProps {
  traceId: string;
  events: TraceEvent[] | undefined;
  onClose: () => void;
}

const FOCUSABLE = "button, summary, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])";

function prettyJson(value: unknown): string {
  return JSON.stringify(value, null, 2) ?? "null";
}

function TraceRow({ event }: { event: TraceEvent }) {
  return (
    <li className="trace-event">
      <p>
        <strong>{event.step}</strong> · attempt {event.attempt} · {event.status}
        {event.error ? ` (${event.error})` : ""}
      </p>
      <p className="muted">
        Cache hit: {event.cache_hit ? "yes" : "no"} · {Math.round(event.duration_ms)} ms ·{" "}
        {event.input_tokens} in / {event.output_tokens} out tokens · ${event.cost_usd.toFixed(4)}
      </p>
      <details>
        <summary>Input</summary>
        <pre>{prettyJson(event.input)}</pre>
      </details>
      <details>
        <summary>Output</summary>
        <pre>{prettyJson(event.output)}</pre>
      </details>
    </li>
  );
}

export function TraceDrawer({ traceId, events, onClose }: TraceDrawerProps) {
  const drawerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const previouslyFocused = document.activeElement as HTMLElement | null;
    drawerRef.current?.querySelector<HTMLElement>(FOCUSABLE)?.focus();
    return () => previouslyFocused?.focus();
  }, []);

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape") {
      event.stopPropagation();
      onClose();
      return;
    }
    if (event.key !== "Tab" || !drawerRef.current) return;
    const focusable = [...drawerRef.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div
        ref={drawerRef}
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="trace-heading"
        onKeyDown={handleKeyDown}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="drawer-header">
          <div>
            <h2 id="trace-heading">Steps behind this reply</h2>
            <p className="muted small">Technical trace {traceId}</p>
          </div>
          <button type="button" className="button" onClick={onClose}>
            Close
          </button>
        </div>
        {events === undefined || events.length === 0 ? (
          <p className="empty">No trace was recorded for this result.</p>
        ) : (
          <ol className="trace-list">
            {events.map((event, index) => (
              <TraceRow key={`${event.step}-${event.attempt}-${index}`} event={event} />
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
