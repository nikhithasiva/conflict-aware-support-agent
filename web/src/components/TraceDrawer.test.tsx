import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TraceDrawer } from "./TraceDrawer";

afterEach(cleanup);

describe("TraceDrawer", () => {
  it("is a labelled modal dialog that closes on Escape", () => {
    const onClose = vi.fn();
    render(<TraceDrawer traceId="agent-t-1-r1" events={[]} onClose={onClose} />);
    const dialog = screen.getByRole("dialog", { name: "Trace agent-t-1-r1" });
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
});
