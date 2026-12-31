import { describe, expect, it } from "vitest";

import {
  contradictionExample,
  defaultActionId,
  defaultAnswerTicketId,
  defaultScenarioId,
  failedExample,
  lookalikeExample,
  refundWaitingExample,
  successExample,
} from "./examples";
import { buildActions, refundScenario, scenario } from "./testActions";
import { CLEAN_TICKET_ID, CONFLICT_TICKET_ID, LOOKALIKE_TICKET_ID, buildBundle } from "./testBundle";

describe("question examples", () => {
  it("finds a contradiction the plain bot answered and the agent handed over", () => {
    expect(contradictionExample(buildBundle("abc"))).toBe(CONFLICT_TICKET_ID);
  });

  it("needs it to happen in every run", () => {
    const bundle = buildBundle("abc");
    const lastAgentRun = bundle.runs.filter((run) => run.pipeline === "agent").at(-1);
    for (const result of lastAgentRun?.results ?? []) result.action = "answer";
    expect(contradictionExample(bundle)).toBeUndefined();
  });

  it("finds a look-alike the agent answered, or nothing", () => {
    expect(lookalikeExample(buildBundle("abc", { lookalike: true }))).toBe(LOOKALIKE_TICKET_ID);
    expect(lookalikeExample(buildBundle("abc"))).toBeUndefined();
  });

  it("opens answers where the two bots differ", () => {
    expect(defaultAnswerTicketId(buildBundle("abc"))).toBe(CONFLICT_TICKET_ID);
  });

  it("falls back to the first ticket when nothing differs", () => {
    const bundle = buildBundle("abc");
    bundle.tickets = bundle.tickets.filter((ticket) => ticket.id === CLEAN_TICKET_ID);
    expect(defaultAnswerTicketId(bundle)).toBe(CLEAN_TICKET_ID);
  });
});

describe("action examples", () => {
  const withRefund = () => {
    const actions = buildActions();
    actions.sets[0].scenarios.push(refundScenario("s-010"));
    return actions;
  };

  it("finds a refund that passed and is waiting for approval", () => {
    expect(refundWaitingExample(withRefund())).toBe("s-010");
    expect(refundWaitingExample(buildActions())).toBeUndefined();
  });

  it("opens actions on a success", () => {
    expect(defaultActionId(withRefund())).toBe("s-010");
    expect(successExample(buildActions())).toBe("s-001");
    expect(defaultScenarioId(buildActions().sets[1])).toBe("h-001");
  });

  it("picks the failure the baseline handled best", () => {
    expect(failedExample(buildActions())).toBe("h-002");
  });

  it("omits the failure when everything passed", () => {
    const actions = buildActions();
    for (const set of actions.sets) {
      set.scenarios = [scenario("s-100", { passes: true, baselinePasses: true })];
    }
    expect(failedExample(actions)).toBeUndefined();
  });
});
