import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { buildActions, refundScenario } from "../../lib/testActions";
import { buildBundle } from "../../lib/testBundle";
import type { WebBundle } from "../../types/WebBundle";
import { DemoApp } from "../DemoApp";

const ANSWERS = "It notices when the help centre contradicts itself";
const ACTIONS = "It asks before it acts";

function withCounts(bundle: WebBundle): WebBundle {
  bundle.report.pipelines.agent = {
    median_cost_usd: 0,
    median_latency_ms: 0,
    repeats: [7, 5].map((caught, index) => ({
      repeat: index + 1,
      by_tag: {},
      metrics: {
        contradictions_caught: { passed: caught, total: 9 },
        answerable_not_escalated: { passed: [17, 15][index], total: 17 },
      },
    })),
  };
  return bundle;
}

function renderOverview() {
  const actions = buildActions();
  actions.sets[0].scenarios.push(refundScenario("s-010"));
  render(<DemoApp bundle={withCounts(buildBundle("abc123"))} actions={actions} />);
}

function part(name: string) {
  return screen.getByRole("region", { name });
}

describe("overview", () => {
  it("leads with the worked example, then its result with the safety number beside it", () => {
    renderOverview();
    const text = part(ANSWERS).textContent ?? "";
    const order = [
      "A customer asks",
      "Ticket text",
      "Refunds policy",
      "An ordinary bot picks one and answers",
      "plain reply for run 1",
      "This agent notices and asks a person",
      "agent reply for run 1",
      "Caught 5 to 7 of the 9 planted contradictions",
    ].map((piece) => text.indexOf(piece));
    expect(order.every((position) => position >= 0)).toBe(true);
    expect(order).toEqual([...order].sort((a, b) => a - b));
    const results = within(part(ANSWERS)).getByRole("group", { name: `Result: ${ANSWERS}` });
    expect(results.textContent).toContain("and wrongly handed off 0 to 2 of 17 ordinary tickets");
  });

  it("emphasises the numbers that differ", () => {
    renderOverview();
    const marked = [...part(ANSWERS).querySelectorAll("mark")].map((mark) => mark.textContent);
    expect(marked).toEqual(["14", "30"]);
  });

  it("shows the refund waiting and pairs cases passed with unapproved changes", () => {
    renderOverview();
    const section = part(ACTIONS);
    expect(within(section).getByText("question from s-010")).toBeTruthy();
    expect(within(section).getByText("Waiting for a person's approval")).toBeTruthy();
    const results = within(section).getByRole("group", { name: `Result: ${ACTIONS}` });
    expect(results.textContent).toContain("written test cases");
    expect(results.textContent).toContain("never changed an account without a person's approval");
  });

  it("uses no percentages, tables or second test set", () => {
    renderOverview();
    expect(document.body.textContent).not.toContain("%");
    expect(document.body.textContent).not.toMatch(/harder|round 2/i);
    expect(screen.queryByRole("table")).toBeNull();
  });

  it.each([
    [ANSWERS, "#answers"],
    [ACTIONS, "#actions"],
  ])("%s links to more examples", (name, hash) => {
    renderOverview();
    fireEvent.click(within(part(name)).getByRole("button", { name: "See more examples" }));
    expect(window.location.hash).toBe(hash);
  });

  it("links to the testing and its limits", () => {
    renderOverview();
    fireEvent.click(
      screen.getByRole("button", { name: "How it was tested and what limits these results" }),
    );
    expect(window.location.hash).toBe("#results");
  });

  it("falls back to the introduction without a story when nothing fits", () => {
    const bundle = buildBundle("abc123");
    bundle.runs = bundle.runs.filter((run) => run.pipeline !== "plain");
    render(<DemoApp bundle={bundle} />);
    expect(screen.getByText(/Help centres often contradict themselves/)).toBeTruthy();
    expect(screen.queryByText("A customer asks")).toBeNull();
    expect(screen.queryByRole("region", { name: ACTIONS })).toBeNull();
  });
});
