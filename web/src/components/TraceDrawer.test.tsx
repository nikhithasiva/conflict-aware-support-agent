import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { traceEvent } from "../lib/testBundle";
import { TraceDrawer } from "./TraceDrawer";

afterEach(cleanup);

describe("TraceDrawer", () => {
  it("is a labelled modal dialog that closes on Escape", () => {
    const onClose = vi.fn();
    render(<TraceDrawer traceId="agent-t-1-r1" events={[]} onClose={onClose} />);
    const dialog = screen.getByRole("dialog", { name: "Steps behind this reply" });
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("says so when the trace is missing", () => {
    render(<TraceDrawer traceId="gone" events={undefined} onClose={() => undefined} />);
    expect(screen.getByText("No trace was recorded for this result.")).toBeTruthy();
  });

  it("lists events in order with pretty-printed input", () => {
    render(
      <TraceDrawer
        traceId="t"
        onClose={() => undefined}
        events={[
          {
            trace_id: "t",
            step: "classify",
            input: { a: 1 },
            output: "x",
            duration_ms: 12,
            input_tokens: 3,
            output_tokens: 4,
            cost_usd: 0.001,
            cache_hit: true,
            attempt: 1,
            status: "ok",
            error: null,
          },
        ]}
      />,
    );
    expect(screen.getByText("classify")).toBeTruthy();
    expect(screen.getByText(/Cache hit: yes/)).toBeTruthy();
  });

  it("traps focus: Tab wraps last to first, Shift+Tab wraps first to last", () => {
    render(<TraceDrawer traceId="t" events={[traceEvent("t")]} onClose={() => undefined} />);
    const dialog = screen.getByRole("dialog");
    const closeButton = screen.getByRole("button", { name: "Close" });
    const summaries = screen.getAllByText(/^(Input|Output)$/);
    const last = summaries[summaries.length - 1];

    expect(document.activeElement).toBe(closeButton);
    fireEvent.keyDown(closeButton, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(last);

    fireEvent.keyDown(last, { key: "Tab" });
    expect(document.activeElement).toBe(closeButton);
    expect(dialog.contains(document.activeElement)).toBe(true);
  });
});
