import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ANSWER_CAVEATS, PLAIN_ANSWER_LIMITS } from "../lib/caveats";
import { buildActions } from "../lib/testActions";
import { CLEAN_TICKET_ID, CONFLICT_TICKET_ID, buildBundle } from "../lib/testBundle";
import { DemoApp } from "./DemoApp";

const FIXTURE_WARNING = "Sample data — these numbers are placeholders, not results.";

function open(tab: string) {
  fireEvent.click(screen.getByRole("link", { name: tab }));
}

function openAnswers(commit = "abc123") {
  render(<DemoApp bundle={buildBundle(commit)} />);
  open("Answering questions");
}

function agentLane() {
  return screen.getByRole("region", { name: "This agent" });
}

function selectedTicket() {
  return screen.getByRole("region", { name: /^Ticket tk-/ });
}

describe("repeat switch", () => {
  it("changes which result the lanes show", () => {
    openAnswers();
    const summary = screen.getByText("Showing 1 of 2 repeats — change");
    expect((summary.parentElement as HTMLDetailsElement).open).toBe(false);
    fireEvent.click(summary);
    expect(within(agentLane()).getByText("agent reply for run 1")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Repeat 2" }));

    expect(within(agentLane()).getByText("agent reply for run 2")).toBeTruthy();
    expect(within(agentLane()).queryByText("agent reply for run 1")).toBeNull();
  });
});

describe("answering questions", () => {
  it("opens where the two bots differ and says which was right", () => {
    openAnswers();
    expect(selectedTicket().getAttribute("aria-label")).toBe(`Ticket ${CONFLICT_TICKET_ID}`);
    const verdicts = screen.getByRole("list", { name: "What each bot did" }).textContent;
    expect(verdicts).toContain(
      "The ordinary bot answered the customer. The right move was to hand it to a person",
    );
    expect(verdicts).toContain(
      "The agent handed it to a person, with both quotes. That was the right move.",
    );
  });

  it("filters the list by group", () => {
    openAnswers();
    fireEvent.change(screen.getByLabelText("Show"), { target: { value: "clean" } });
    const list = screen.getByRole("list", { name: "Tickets" });
    expect(within(list).getAllByRole("button")).toHaveLength(1);
    expect(within(list).getByText(CLEAN_TICKET_ID)).toBeTruthy();
  });

  it("can open and close the list on a narrow screen", () => {
    openAnswers();
    const toggle = screen.getByRole("button", { name: /Choose another ticket/ });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(toggle);
    expect(toggle.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: new RegExp(CLEAN_TICKET_ID) }));
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
  });

  it("keeps the chosen ticket when the reader visits another tab", () => {
    openAnswers();
    fireEvent.click(screen.getByRole("button", { name: new RegExp(CLEAN_TICKET_ID) }));
    open("All results");
    open("Answering questions");
    expect(selectedTicket().getAttribute("aria-label")).toBe(`Ticket ${CLEAN_TICKET_ID}`);
  });
});

describe("fixture banner", () => {
  it("shows on every tab when the commit contains fixture", () => {
    render(<DemoApp bundle={buildBundle("fixture-0001")} actions={buildActions()} />);
    for (const tab of ["Overview", "Answering questions", "Taking actions", "All results"]) {
      open(tab);
      expect(screen.getByText(FIXTURE_WARNING, { exact: false })).toBeTruthy();
    }
  });

  it("is absent for a real commit", () => {
    render(<DemoApp bundle={buildBundle("3f2a9c1")} />);
    expect(screen.queryByText(FIXTURE_WARNING, { exact: false })).toBeNull();
  });
});

describe("evidence block", () => {
  it("renders both quotes with title and date for a conflict result", () => {
    openAnswers();
    const evidence = screen.getByRole("region", { name: "The two help articles disagree" });
    expect(within(evidence).getByText("Refunds within 14 days.")).toBeTruthy();
    expect(within(evidence).getByText("Refunds within 30 days.")).toBeTruthy();
    expect(within(evidence).getAllByText("Refunds policy")).toHaveLength(2);
    expect(within(evidence).getByText(/updated 2024-01-05/)).toBeTruthy();
    expect(within(evidence).getByText(/likely out of date/)).toBeTruthy();
  });

  it("folds a long reply behind a disclosure", () => {
    const bundle = buildBundle("abc123");
    for (const run of bundle.runs) {
      for (const result of run.results) result.reply = `${"Opening words. ".repeat(20)}The end.`;
    }
    render(<DemoApp bundle={bundle} />);
    open("Answering questions");
    const summary = within(agentLane()).getByText("Show full reply");
    expect(summary.tagName).toBe("SUMMARY");
    expect((summary.parentElement as HTMLDetailsElement).open).toBe(false);
  });

  it("renders nothing for a non-conflict result", () => {
    openAnswers();
    fireEvent.click(screen.getByRole("button", { name: new RegExp(CLEAN_TICKET_ID) }));
    expect(screen.queryByRole("region", { name: "The two help articles disagree" })).toBeNull();
    expect(screen.queryByText("Refunds within 14 days.")).toBeNull();
  });
});

describe("disclosures", () => {
  it("are native summary elements that take keyboard focus and toggle", () => {
    openAnswers();
    const summary = within(agentLane()).getByText("Show details");
    expect(summary.tagName).toBe("SUMMARY");
    summary.focus();
    expect(document.activeElement).toBe(summary);
    const details = summary.parentElement as HTMLDetailsElement;
    expect(details.open).toBe(false);
    fireEvent.click(summary);
    expect(details.open).toBe(true);
  });
});

describe("trace drawer from the page", () => {
  it("returns focus to the trace button on close", () => {
    openAnswers();
    const button = within(agentLane()).getByRole("button", { name: "View the recorded steps" });
    button.focus();
    fireEvent.click(button);
    expect(screen.getByRole("dialog", { name: "Steps behind this reply" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(document.activeElement).toBe(button);
  });
});

describe("deep links", () => {
  it("opens the tab and item named in the hash", () => {
    window.history.replaceState(null, "", `#answers/${CLEAN_TICKET_ID}`);
    render(<DemoApp bundle={buildBundle("abc123")} />);
    expect(selectedTicket().getAttribute("aria-label")).toBe(`Ticket ${CLEAN_TICKET_ID}`);
    expect(
      screen.getByRole("link", { name: "Answering questions" }).getAttribute("aria-current"),
    ).toBe("page");
  });

  it("opens a scenario by its id, in whichever round holds it", () => {
    window.history.replaceState(null, "", "#actions/s-002");
    render(<DemoApp bundle={buildBundle("abc123")} actions={buildActions()} />);
    expect(screen.getByText("The agent got this wrong.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "First test set" }).getAttribute("aria-pressed")).toBe(
      "true",
    );
  });

  it("writes the hash as the reader moves, and follows later changes", async () => {
    openAnswers();
    expect(window.location.hash).toBe("#answers");
    fireEvent.click(screen.getByRole("button", { name: new RegExp(CLEAN_TICKET_ID) }));
    expect(window.location.hash).toBe(`#answers/${CLEAN_TICKET_ID}`);
    window.location.hash = "#results";
    await waitFor(() => expect(screen.getByRole("heading", { name: "All results" })).toBeTruthy());
  });

  it("falls back for an unknown item or tab", () => {
    window.history.replaceState(null, "", "#answers/nope");
    render(<DemoApp bundle={buildBundle("abc123")} />);
    expect(selectedTicket().getAttribute("aria-label")).toBe(`Ticket ${CONFLICT_TICKET_ID}`);
  });
});

describe("answer caveats", () => {
  it("are on the results tab, worded exactly as the README does", () => {
    const readme = readFileSync(path.join(process.cwd(), "..", "README.md"), "utf-8").replace(
      /[*`]/g,
      "",
    );
    render(<DemoApp bundle={buildBundle("abc123")} />);
    open("All results");
    for (const caveat of ANSWER_CAVEATS) {
      expect(readme).toContain(caveat);
      expect(screen.getAllByText(caveat).length).toBeGreaterThan(0);
    }
    for (const limit of PLAIN_ANSWER_LIMITS) {
      expect(screen.getAllByText(limit)[0].closest("details")).toBeNull();
    }
  });
});
