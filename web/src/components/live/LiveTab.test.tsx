import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { buildBundle } from "../../lib/testBundle";
import { DemoApp } from "../DemoApp";

const BASE = "http://api.test";

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

const ticket = {
  id: "tk-1",
  customer_id: "c-1",
  customer_name: "Priya",
  text: "I want my money back.",
  status: "open",
  created_at: "2026-03-20T10:00:00Z",
};

const action = {
  id: "a-1",
  ticket_id: "tk-1",
  type: "refund",
  status: "pending",
  payload: { invoice_id: "inv-1", amount_cents: 46800 },
};

const approval = {
  action,
  ticket,
  customer: { id: "c-1", name: "Priya", email: "priya@example.org" },
  policy_check: {
    id: "pc-1",
    question: "Refundable?",
    verdict: "consistent",
    claims: [{ article_id: "refunds-policy", quote: "Thirty days.", claim: "30 days" }],
  },
};

function detail(replied: boolean, state?: string) {
  return {
    ticket,
    messages: replied
      ? [
          { id: "tm-1", author: "customer", body: "Refund please", created_at: "x" },
          { id: "tm-2", author: "agent", body: "A teammate must approve.", created_at: "x" },
        ]
      : [],
    internal_notes: [],
    pending_actions: state ? [{ ...action, status: state }] : [],
    policy_checks: [],
  };
}

interface Options {
  send?: () => Promise<Response> | Response;
  decide?: () => Response;
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

/** A tiny server: a send adds a reply and an approval, a decision empties the queue. */
function fakeServer(options: Options = {}) {
  let replied = false;
  let queue: unknown[] = [];
  let state: string | undefined;
  const turn = () => {
    replied = true;
    queue = [approval];
    state = "pending";
    return json({
      output: { reply: "A teammate must approve.", status: "pending_approval" },
      run_status: "completed",
      tool_calls: [
        { tool: "get_ticket", arguments: { ticket_id: "tk-1" }, ok: true, error_code: null },
        { tool: "propose_refund", arguments: {}, ok: true, error_code: null },
      ],
      ticket: detail(true),
    });
  };
  const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.slice(BASE.length);
    if (path === "/api/tickets") return json([ticket]);
    if (path === "/api/tickets/tk-1") return json(detail(replied, state));
    if (path === "/api/tickets/tk-1/audit") return json([]);
    if (path === "/api/approvals") return json(queue);
    if (path === "/api/tickets/tk-1/messages") return (options.send ?? turn)();
    if (path === "/api/approvals/a-1/approve" && init?.method === "POST") {
      if (options.decide) return options.decide();
      queue = [];
      state = "executed";
      return json({});
    }
    return json({ message: "unexpected" }, 500);
  });
  vi.stubGlobal("fetch", fetcher);
  return { fetcher, turn };
}

async function openLive() {
  vi.stubEnv("NEXT_PUBLIC_LIVE_API", BASE);
  render(<DemoApp bundle={buildBundle("abc123")} />);
  fireEvent.click(screen.getByRole("link", { name: "Live" }));
  await screen.findByLabelText("Customer message");
}

function send(message: string) {
  fireEvent.change(screen.getByLabelText("Customer message"), { target: { value: message } });
  fireEvent.click(screen.getByRole("button", { name: /^Send/ }));
}

describe("public build", () => {
  it("has no Live tab and calls nothing without the variable", () => {
    vi.stubEnv("NEXT_PUBLIC_LIVE_API", "");
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    render(<DemoApp bundle={buildBundle("abc123")} />);
    expect(screen.queryByRole("link", { name: "Live" })).toBeNull();
    expect(fetcher).not.toHaveBeenCalled();
  });
});

describe("live mode", () => {
  it("shows that the agent is working, then its tool calls and reply in order", async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => (release = resolve));
    const server = fakeServer({ send: () => gate.then(() => server.turn()) });
    await openLive();

    send("Refund please");
    expect(screen.getByRole("status").textContent).toContain("The agent is working");
    expect(screen.getByRole("button", { name: /Sending/ })).toHaveProperty("disabled", true);
    release();

    const calls = await screen.findByRole("list", { name: "Tool calls, in order" });
    expect(within(calls).getAllByRole("listitem").map((item) => item.querySelector("code")?.textContent)).toEqual(
      ["get_ticket", "propose_refund"],
    );
    const messages = screen.getByRole("list", { name: "Messages on this ticket" }).textContent ?? "";
    expect(messages.indexOf("get_ticket")).toBeGreaterThan(messages.indexOf("Refund please"));
    expect(messages.indexOf("A teammate must approve.")).toBeGreaterThan(
      messages.indexOf("propose_refund"),
    );
    expect(screen.queryByText(/The agent is working/)).toBeNull();
  });

  it("lists a pending action with its quotes and approves it as supervisor", async () => {
    const { fetcher } = fakeServer();
    await openLive();
    send("Refund please");

    const queue = screen.getByRole("region", { name: "Approval queue" });
    expect(await within(queue).findByText("Refund $468.00 on inv-1")).toBeTruthy();
    expect(screen.getByText(/Thirty days\./)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));

    await screen.findByText("Nothing is waiting for approval.");
    expect(await screen.findByText("Approved and carried out")).toBeTruthy();
    const call = fetcher.mock.calls.find(([url]) => url.endsWith("/approve"));
    expect(call?.[1]?.headers).toEqual({ "X-Role": "supervisor" });
  });

  it.each([
    [429, "The daily limit of 100 agent turns is used up."],
    [403, "Only a supervisor can decide a pending action."],
  ])("shows a %i refusal as readable text", async (status, message) => {
    fakeServer({ send: () => json({ code: "x", message }, status) });
    await openLive();
    send("Hello");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(String(status));
    expect(alert.textContent).toContain(message);
    await waitFor(() =>
      expect(screen.getByLabelText("Customer message")).toHaveProperty("value", "Hello"),
    );
  });

  it("says when the API is down", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));
    vi.stubEnv("NEXT_PUBLIC_LIVE_API", BASE);
    render(<DemoApp bundle={buildBundle("abc123")} />);
    fireEvent.click(screen.getByRole("link", { name: "Live" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Cannot reach the live API");
  });
});
