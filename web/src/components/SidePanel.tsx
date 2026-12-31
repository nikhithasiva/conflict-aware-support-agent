import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";

interface SidePanelProps {
  title: string;
  headingId: string;
  toggleLabel: string;
  /** Changes when the reader picks something, which closes the panel on a narrow screen. */
  selection: string | undefined;
  children: ReactNode;
}

/** A list beside the detail on a wide screen; a collapsed list above it on a narrow one. */
export function SidePanel({ title, headingId, toggleLabel, selection, children }: SidePanelProps) {
  const [openedFor, setOpenedFor] = useState<{ selection: string | undefined } | undefined>();
  const open = openedFor !== undefined && openedFor.selection === selection;
  const bodyRef = useRef<HTMLDivElement>(null);

  /** Scrolls only the list, never the page, so a deep-linked item is in view. */
  useEffect(() => {
    const current = bodyRef.current?.querySelector<HTMLElement>("[aria-current]");
    const list = current?.closest("ul");
    if (!current || !list) return;
    const offset = current.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (offset < 0 || offset + current.offsetHeight > list.clientHeight) list.scrollTop += offset;
  }, [selection]);

  return (
    <section className="side-panel card" aria-labelledby={headingId}>
      <h3 id={headingId}>{title}</h3>
      <button
        type="button"
        className="button side-toggle"
        aria-expanded={open}
        onClick={() => setOpenedFor(open ? undefined : { selection })}
      >
        {open ? "Hide the list" : toggleLabel}
      </button>
      <div ref={bodyRef} className={`side-body${open ? " side-body-open" : ""}`}>{children}</div>
    </section>
  );
}
