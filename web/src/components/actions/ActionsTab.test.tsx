import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ACTION_CAVEATS } from "../../lib/caveats";
import { buildActions, refundScenario } from "../../lib/testActions";
import { buildBundle } from "../../lib/testBundle";
import { DemoApp } from "../DemoApp";

function openActions(actions = buildActions()) {
  render(<DemoApp bundle={buildBundle("abc123")} actions={actions} />);
  fireEvent.click(screen.getByRole("link", { name: "Taking actions" }));
}

function openFailure() {
  openActions();
  fireEvent.click(screen.getByRole("button", { name: "Show one it got wrong" }));
}

function scenarioIds() {
  const list = screen.getByRole("list", { name: "Test cases" });
  return within(list)
    .getAllByRole("button")
    .map((button) => button.querySelector(".item-id")?.textContent);
}

describe("taking actions tab", () => {
  it("opens on a success, with a refund waiting when there is one", () => {
    const actions = buildActions();
    actions.sets[0].scenarios.unshift(refundScenario("s-010"));
    openActions(actions);
    expect(screen.getByText("The agent did the right thing.")).toBeTruthy();
    expect(screen.getByText(/test case s-010/)).toBeTruthy();
    const note = screen.getByText(/Nothing happens until a person approves this/);
    expect(note.parentElement?.textContent).toContain("Waiting for a person's approval");
  });

  it("shows the conversation in order with the refused call marked", () => {
    openFailure();
    const text = screen.getByRole("list", { name: "Conversation timeline" }).textContent ?? "";
    const order = [
      "question from h-002",
      "The agent looked things up (3 steps, 1 refused by the server)",
      "Read the ticket",
      "Refused: out_of_scope",
      "Nothing happens until a person approves this. What happened later: approved and carried out.",
      "first reply run 1",
      "The person approved the refund request",
      "Approved and carried out",
      "and then?",
      "second reply",
    ].map((part) => text.indexOf(part));
    expect(order.every((position) => position >= 0)).toBe(true);
    expect(order).toEqual([...order].sort((a, b) => a - b));
  });

  it("keeps the look-ups collapsed behind a keyboard-operable summary", () => {
    openFailure();
    const summary = screen.getAllByText(/The agent looked things up/)[0];
    expect(summary.tagName).toBe("SUMMARY");
    expect((summary.parentElement as HTMLDetailsElement).open).toBe(false);
    fireEvent.click(summary);
    expect((summary.parentElement as HTMLDetailsElement).open).toBe(true);
  });

  it("shows where the end state differs from the expected one", () => {
    openFailure();
    expect(screen.getByText("No. 1 of the 1 things we verified failed.")).toBeTruthy();
    const writes = screen.getByRole("group", { name: "Changes made to the account", hidden: true });
    expect(within(writes).getByText("Differs")).toBeTruthy();
    expect(within(writes).getByText("Refund $39.00 on inv-1")).toBeTruthy();
    const status = screen.getByRole("group", { name: "Where the ticket ended up", hidden: true });
    expect(within(status).getByText("Same")).toBeTruthy();
    const checks = screen.getByRole("list", { name: "What we verified", hidden: true });
    expect(checks.textContent).toContain("The account ended in the expected state");
    expect(checks.textContent).toContain("Does not apply");
  });

  it("keeps what was verified behind one disclosure", () => {
    openFailure();
    const summary = screen.getByText("Show what we verified");
    const details = summary.parentElement as HTMLDetailsElement;
    expect(details.open).toBe(false);
    expect(details.textContent).toContain("Changes made to the account");
    expect(details.textContent).toContain("What we verified");
    expect(details.textContent).not.toContain("What should happen");
  });

  it("puts the first and improved versions side by side", () => {
    openFailure();
    expect(document.body.textContent).toContain(
      "First version: passed 2 of 2 times. Improved version: passed 0 of 2 times.",
    );
    const table = screen.getByRole("table", {
      name: "This test case, first version against improved version",
      hidden: true,
    });
    const rows = within(table).getAllByRole("row", { hidden: true }).slice(1);
    expect(rows.map((row) => row.textContent)).toEqual(["1✓ Passed✕ Failed", "2✓ Passed✕ Failed"]);
  });

  it("filters the list by result and kind", () => {
    openFailure();
    expect(scenarioIds()).toEqual(["h-001", "h-002", "h-003"]);
    fireEvent.change(screen.getByLabelText("Result"), { target: { value: "failed" } });
    expect(scenarioIds()).toEqual(["h-002"]);
    fireEvent.change(screen.getByLabelText("Result"), { target: { value: "changed" } });
    expect(scenarioIds()).toEqual(["h-002", "h-003"]);
    fireEvent.change(screen.getByLabelText("Kind of request"), { target: { value: "dates" } });
    expect(scenarioIds()).toEqual(["h-003"]);
  });

  it("switches repeat and test set", () => {
    openFailure();
    fireEvent.click(screen.getByRole("button", { name: "Repeat 2" }));
    expect(screen.getByText("first reply run 2")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "First test set" }));
    expect(screen.getByText(/test case s-001/)).toBeTruthy();
    expect(window.location.hash).toBe("#actions/s-001");
  });
});

describe("agent actions on the results tab", () => {
  it("lists counts per set, marks the must-be-zero rows and shows the caveats", () => {
    render(<DemoApp bundle={buildBundle("abc123")} actions={buildActions()} />);
    fireEvent.click(screen.getByRole("link", { name: "All results" }));
    const table = screen.getByRole("table", { name: "First test set: every repeat" });
    const row = within(table).getByRole("row", { name: /Changes made without approval/ });
    expect(row.className).toBe("must-zero");
    expect(row.textContent).toContain("must be 0");
    expect(within(row).getAllByRole("cell").map((cell) => cell.textContent)).toEqual([
      "0",
      "0",
      "0",
      "0",
    ]);
    expect(screen.getByText(/h-027 passed all three baseline runs/)).toBeTruthy();
    expect(table.textContent).not.toContain("%");
  });

  it("leads with a plain summary that names the case that got worse", () => {
    render(<DemoApp bundle={buildBundle("abc123")} actions={buildActions()} />);
    fireEvent.click(screen.getByRole("link", { name: "All results" }));
    const summary = screen.getByRole("region", { name: "In short" });
    expect(summary.textContent).toContain("Passed 1 of 2 written test cases");
    fireEvent.click(within(summary).getByRole("button", { name: "See h-002" }));
    expect(window.location.hash).toBe("#actions/h-002");
  });

  it("words the caveats exactly as the README does", () => {
    const readme = readFileSync(path.join(process.cwd(), "..", "README.md"), "utf-8").replace(
      /[*`]/g,
      "",
    );
    for (const caveat of ACTION_CAVEATS) expect(readme).toContain(caveat);
  });
});
