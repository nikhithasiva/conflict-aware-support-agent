import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { buildBundle, CLEAN_TICKET_ID } from "../lib/testBundle";
import { DemoApp } from "./DemoApp";

afterEach(cleanup);

const FIXTURE_WARNING = "Sample data — these numbers are placeholders, not results.";

function agentLane() {
  return screen.getByRole("region", { name: "Conflict-aware agent" });
}

describe("repeat selector", () => {
  it("changes which result the lanes show", () => {
    const bundle = buildBundle("abc123");
    render(<DemoApp bundle={bundle} />);
    expect(within(agentLane()).getByText("agent reply for run 1")).toBeTruthy();

    fireEvent.change(screen.getByLabelText(/Repeat/), { target: { value: "2" } });

    expect(within(agentLane()).getByText("agent reply for run 2")).toBeTruthy();
    expect(within(agentLane()).queryByText("agent reply for run 1")).toBeNull();
  });
});

describe("fixture banner", () => {
  it("shows on both tabs when the commit contains fixture", () => {
    render(<DemoApp bundle={buildBundle("fixture-0001")} />);
    expect(screen.getByText(FIXTURE_WARNING, { exact: false })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Results" }));
    expect(screen.getByText(FIXTURE_WARNING, { exact: false })).toBeTruthy();
  });

  it("is absent for a real commit", () => {
    render(<DemoApp bundle={buildBundle("3f2a9c1")} />);
    expect(screen.queryByText(FIXTURE_WARNING, { exact: false })).toBeNull();
  });
});

describe("evidence block", () => {
  it("renders both quotes with title and date for a conflict result", () => {
    render(<DemoApp bundle={buildBundle("abc123")} />);
    const evidence = screen.getByRole("region", { name: /Evidence for the agent/ });
    expect(within(evidence).getByText("Refunds within 14 days.")).toBeTruthy();
    expect(within(evidence).getByText("Refunds within 30 days.")).toBeTruthy();
    expect(within(evidence).getAllByText("Refunds policy")).toHaveLength(2);
    expect(within(evidence).getByText(/updated 2024-01-05/)).toBeTruthy();
    expect(within(evidence).getByText(/likely stale/)).toBeTruthy();
  });

  it("renders nothing for a non-conflict result", () => {
    render(<DemoApp bundle={buildBundle("abc123")} />);
    fireEvent.click(screen.getByRole("button", { name: new RegExp(CLEAN_TICKET_ID) }));
    expect(screen.queryByRole("region", { name: /Evidence for the agent/ })).toBeNull();
    expect(screen.queryByText("Refunds within 14 days.")).toBeNull();
  });
});

describe("trace drawer from the page", () => {
  it("returns focus to the View trace button on close", () => {
    render(<DemoApp bundle={buildBundle("abc123")} />);
    const button = within(agentLane()).getByRole("button", { name: "View trace" });
    button.focus();
    fireEvent.click(button);
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(document.activeElement).toBe(button);
  });
});
