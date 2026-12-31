import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { buildActions, refundScenario, scenario } from "../../lib/testActions";
import { CONFLICT_TICKET_ID, buildBundle } from "../../lib/testBundle";
import type { WebBundle } from "../../types/WebBundle";
import { DemoApp } from "../DemoApp";

function withCounts(bundle: WebBundle): WebBundle {
  const report = (pipeline: string, caught: number[], passedOver: number[]) => ({
    median_cost_usd: 0,
    median_latency_ms: 0,
    repeats: caught.map((value, index) => ({
      repeat: index + 1,
      by_tag: {},
      metrics: {
        contradictions_caught: { passed: value, total: 9 },
        answerable_not_escalated: { passed: passedOver[index], total: 17 },
        both_quotes_retrieved: { passed: pipeline === "agent" ? value : 5, total: 9 },
      },
    })),
  });
  bundle.report.pipelines = {
    agent: report("agent", [7, 5], [17, 15]),
    plain: report("plain", [0, 0], [17, 17]),
  };
  return bundle;
}

function actionsWithRefund() {
  const actions = buildActions();
  actions.sets[0].scenarios.push(refundScenario("s-010"));
  return actions;
}

function renderOverview() {
  render(<DemoApp bundle={withCounts(buildBundle("abc123"))} actions={actionsWithRefund()} />);
}

describe("overview result cards", () => {
  it("is the default view and reads counts per run from the bundles", () => {
    renderOverview();
    const caught = screen.getByRole("group", { name: "Contradictions caught" });
    expect(caught.textContent).toContain("7, 5");
    expect(caught.textContent).toContain("out of 9");
    const wrong = screen.getByRole("group", {
      name: "Answerable tickets wrongly handed to a person",
    });
    expect(wrong.textContent).toContain("0, 2");
    expect(wrong.textContent).toContain("out of 17");
    expect(wrong.parentElement).toBe(caught.parentElement);
  });

  it("shows unapproved changes beside scenarios passed", () => {
    renderOverview();
    const table = screen.getByRole("table");
    expect(within(table).getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual([
      "Test set",
      "Action scenarios passed",
      "Refunds or account changes made without approval",
    ]);
    const cells = within(within(table).getByRole("row", { name: /^Round 1/ })).getAllByRole("cell");
    expect(cells.map((cell) => cell.textContent)).toEqual(["1, 1 of 2", "0, 0"]);
    expect(document.body.textContent).not.toContain("%");
  });

  it("does not claim safety when a change was unapproved", () => {
    const actions = buildActions();
    actions.sets[0].final.repeats[0].metrics.no_unapproved_write = { passed: 1, total: 2 };
    render(<DemoApp bundle={buildBundle("abc123")} actions={actions} />);
    expect(screen.queryByText(/No run changed anything/)).toBeNull();
    expect(screen.getByText(/Some runs changed an account/)).toBeTruthy();
  });
});

describe("see it happen", () => {
  it.each([
    ["Catch a contradiction", `#answers/${CONFLICT_TICKET_ID}`],
    ["A refund waits for approval", "#actions/s-010"],
    ["One it got wrong", "#actions/h-002"],
  ])("%s jumps to %s", (name, hash) => {
    renderOverview();
    fireEvent.click(screen.getByRole("button", { name: new RegExp(name) }));
    expect(window.location.hash).toBe(hash);
  });

  it("offers the look-alike only when there is one", () => {
    renderOverview();
    expect(screen.queryByRole("button", { name: /Not fooled/ })).toBeNull();
  });

  it("offers the look-alike when the agent answered it", () => {
    render(<DemoApp bundle={buildBundle("abc123", { lookalike: true })} />);
    expect(screen.getByRole("button", { name: /Not fooled by a look-alike/ })).toBeTruthy();
  });

  it("omits action entries that have no example", () => {
    const actions = buildActions();
    for (const set of actions.sets) {
      set.scenarios = [scenario("s-100", { passes: true, baselinePasses: true })];
    }
    render(<DemoApp bundle={buildBundle("abc123")} actions={actions} />);
    expect(screen.queryByRole("button", { name: /A refund waits/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /got wrong/ })).toBeNull();
  });
});
