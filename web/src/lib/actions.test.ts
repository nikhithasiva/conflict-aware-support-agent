import { describe, expect, it } from "vitest";

import {
  buildTimeline,
  changedSinceBaseline,
  compareOutcome,
  filterScenarios,
  firstFailedRepeat,
  keyArguments,
} from "./actions";
import { buildActions, scenario } from "./testActions";

const failing = scenario("s-9", { passes: false, baselinePasses: true });

describe("filters", () => {
  const scenarios = buildActions().sets[1].scenarios;
  const ids = (filter: Parameters<typeof filterScenarios>[1]) =>
    filterScenarios(scenarios, filter).map((item) => item.id);

  it("filters by category, failure and change", () => {
    expect(ids({ category: "multi_turn", show: "all" })).toEqual(["h-002"]);
    expect(ids({ category: "all", show: "failed" })).toEqual(["h-002"]);
    expect(ids({ category: "all", show: "changed" })).toEqual(["h-002", "h-003"]);
  });

  it("does not count a scenario with the same number of passes as changed", () => {
    expect(changedSinceBaseline(scenarios[0])).toBe(false);
  });
});

describe("timeline", () => {
  it("orders each turn and puts the supervisor's decision between them", () => {
    const entries = buildTimeline(failing, failing.final[0]);
    expect(entries.map((entry) => entry.kind)).toEqual([
      "customer",
      "tools",
      "proposal",
      "reply",
      "decision",
      "customer",
      "tools",
      "reply",
    ]);
  });

  it("has no action for a decision made before anything was requested", () => {
    const run = { ...failing.final[0] };
    run.end_state = { ...run.end_state, pending_actions: [] };
    const decision = buildTimeline(failing, run).find((entry) => entry.kind === "decision");
    expect(decision?.kind === "decision" && decision.action).toBeFalsy();
  });
});

describe("expected against actual", () => {
  it("marks what differs", () => {
    const rows = compareOutcome(failing, failing.final[0]);
    const matches = Object.fromEntries(rows.map((item) => [item.label, item.matches]));
    expect(matches).toEqual({
      "What the agent reported": true,
      "Where the ticket ended up": true,
      "Requests sent for approval": false,
      "Changes made to the account": false,
    });
    expect(rows[3].actual).toEqual(["Refund $39.00 on inv-1"]);
  });
});

describe("key arguments", () => {
  it("drops the ticket id and idempotency key and formats money", () => {
    const shown = keyArguments({ ticket_id: "t", idempotency_key: "k", amount_cents: 1200 });
    expect(shown).toEqual([{ name: "amount", value: "$12.00" }]);
  });
});

describe("first failed run", () => {
  it("is the earliest run that did not pass", () => {
    expect(firstFailedRepeat(failing)).toBe(1);
    expect(firstFailedRepeat(scenario("s-1", { passes: true, baselinePasses: true }))).toBeUndefined();
  });
});
