import { describe, expect, it } from "vitest";

import {
  buildTimeline,
  changedSinceBaseline,
  compareOutcome,
  defaultScenarioId,
  defaultSet,
  filterScenarios,
  keyArguments,
} from "./actions";
import { buildActions, scenario } from "./testActions";

const failing = scenario("s-9", { passes: false, baselinePasses: true });

describe("defaults", () => {
  it("opens round 2 on the first failed scenario", () => {
    const set = defaultSet(buildActions());
    expect(set?.id).toBe("round2");
    expect(defaultScenarioId(set)).toBe("h-002");
  });

  it("prefers h-027 when the set has it", () => {
    const set = buildActions().sets[1];
    set.scenarios.push(scenario("h-027", { passes: true, baselinePasses: true }));
    expect(defaultScenarioId(set)).toBe("h-027");
  });
});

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
      "Reported status": true,
      "Ticket status": true,
      "Requested actions": false,
      "Executed writes": false,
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
