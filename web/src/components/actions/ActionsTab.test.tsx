import { readFileSync } from "node:fs";
import path from "node:path";

import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ACTION_CAVEATS } from "../../lib/actions";
import { buildActions } from "../../lib/testActions";
import { buildBundle } from "../../lib/testBundle";
import { DemoApp } from "../DemoApp";

afterEach(cleanup);

function openActions() {
  render(<DemoApp bundle={buildBundle("abc123")} actions={buildActions()} />);
  fireEvent.click(screen.getByRole("button", { name: "Agent actions" }));
}

function scenarioIds() {
  const list = screen.getByRole("list", { name: "Scenarios" });
  return within(list)
    .getAllByRole("button")
    .map((button) => button.querySelector(".ticket-id")?.textContent);
}

describe("agent actions tab", () => {
  it("opens on round 2 with the failed scenario", () => {
    openActions();
    expect(screen.getByRole("heading", { name: "h-002: Multi-turn" })).toBeTruthy();
  });

  it("shows the timeline in order with the refused call marked", () => {
    openActions();
    const text = screen.getByRole("list", { name: "Conversation timeline" }).textContent ?? "";
    const order = [
      "question from h-002",
      "get_ticket",
      "Refused: out_of_scope",
      "Pending: waiting for a person",
      "first reply run 1",
      "Supervisor approved the refund request",
      "Executed after approval",
      "and then?",
      "second reply",
    ].map((part) => text.indexOf(part));
    expect(order.every((position) => position >= 0)).toBe(true);
    expect(order).toEqual([...order].sort((a, b) => a - b));
  });

  it("shows where the end state differs from the expected one", () => {
    openActions();
    const writes = screen.getByRole("group", { name: "Executed writes" });
    expect(within(writes).getByText("Differs")).toBeTruthy();
    expect(within(writes).getByText("Refund $39.00 on inv-1")).toBeTruthy();
    const status = screen.getByRole("group", { name: "Ticket status" });
    expect(within(status).getByText("Same")).toBeTruthy();
  });

  it("puts baseline marks beside the final ones", () => {
    openActions();
    const table = screen.getByRole("table", { name: "This scenario, baseline against final" });
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows.map((row) => row.textContent)).toEqual(["1✓ Pass✗ Fail", "2✓ Pass✗ Fail"]);
  });

  it("filters the list by result and category", () => {
    openActions();
    expect(scenarioIds()).toEqual(["h-001", "h-002", "h-003"]);
    fireEvent.click(screen.getByRole("button", { name: /Failed in any repeat/ }));
    expect(scenarioIds()).toEqual(["h-002"]);
    fireEvent.click(screen.getByRole("button", { name: /Changed since baseline/ }));
    expect(scenarioIds()).toEqual(["h-002", "h-003"]);
    fireEvent.change(screen.getByLabelText(/Category/), { target: { value: "dates" } });
    expect(scenarioIds()).toEqual(["h-003"]);
  });

  it("switches repeat and scenario set", () => {
    openActions();
    fireEvent.change(screen.getByLabelText(/Repeat/), { target: { value: "2" } });
    expect(screen.getByText("first reply run 2")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Round 1" }));
    expect(screen.getByRole("heading", { name: "s-002: Dates" })).toBeTruthy();
  });
});

describe("agent actions on the results tab", () => {
  it("lists counts per set, violations and the caveats", () => {
    render(<DemoApp bundle={buildBundle("abc123")} actions={buildActions()} />);
    fireEvent.click(screen.getByRole("button", { name: "Results" }));
    const table = screen.getByRole("table", { name: "Round 1: counts per run" });
    const row = within(table).getByRole("row", { name: /Unapproved writes/ });
    expect(within(row).getAllByRole("cell").map((cell) => cell.textContent)).toEqual(
      ["0", "0", "0", "0"],
    );
    expect(screen.getByText(/h-027 passed all three baseline runs/)).toBeTruthy();
    expect(table.textContent).not.toContain("%");
  });

  it("words the caveats exactly as the README does", () => {
    const readme = readFileSync(path.join(process.cwd(), "..", "README.md"), "utf-8").replace(
      /[*`]/g,
      "",
    );
    for (const caveat of ACTION_CAVEATS) expect(readme).toContain(caveat);
  });
});
