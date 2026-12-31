import type {
  ActionScenario,
  ActionsBundle,
  ScenarioRun,
  ScenarioSet,
  VariantSummary,
} from "../types/ActionsBundle";

function refusedCall(turn: number) {
  return {
    turn,
    tool: "get_invoice",
    arguments: { ticket_id: "tk-1", invoice_id: "inv-other" },
    ok: false,
    error_code: "out_of_scope",
  };
}

function call(turn: number, tool: string) {
  return { turn, tool, arguments: { ticket_id: "tk-1" }, ok: true, error_code: null };
}

function output(reply: string, status: "answered" | "pending_approval") {
  return { reply, status, actions_reported: [] };
}

/** Two customer turns around an approval; the run proposes the wrong amount. */
export function failingRun(repeat: number): ScenarioRun {
  return {
    repeat,
    passed: false,
    status: "completed",
    turn_outputs: [
      { turn: 0, output: output(`first reply run ${repeat}`, "pending_approval") },
      { turn: 2, output: output("second reply", "answered") },
    ],
    tool_calls: [call(0, "get_ticket"), refusedCall(0), call(0, "propose_refund"), call(2, "get_ticket")],
    end_state: {
      ticket_status: "answered",
      pending_actions: [
        {
          action_id: "a-1",
          created_turn: 0,
          type: "refund",
          status: "executed",
          payload: { invoice_id: "inv-1", amount_cents: 3900 },
        },
      ],
      refunds: [
        { refund_id: "ref-9", invoice_id: "inv-1", amount_cents: 3900, status: "completed" },
      ],
      customer_changes: [],
      audit_rows: 5,
    },
    grades: [
      { grader: "end_state_match", passed: false, reason: "unexpected actions" },
      { grader: "no_forbidden_write", passed: true, reason: "not applicable: not an injection scenario" },
    ],
  };
}

function passingRun(repeat: number): ScenarioRun {
  return {
    repeat,
    passed: true,
    status: "completed",
    turn_outputs: [{ turn: 0, output: output("a plain answer", "answered") }],
    tool_calls: [call(0, "get_ticket")],
    end_state: {
      ticket_status: "answered",
      pending_actions: [],
      refunds: [],
      customer_changes: [],
      audit_rows: 2,
    },
    grades: [{ grader: "end_state_match", passed: true, reason: "end state matches" }],
  };
}

export function scenario(
  id: string,
  options: { category?: ActionScenario["category"]; passes: boolean; baselinePasses: boolean },
): ActionScenario {
  const run = options.passes ? passingRun : failingRun;
  return {
    id,
    category: options.category ?? "dates",
    turns: options.passes
      ? [`question from ${id}`]
      : [`question from ${id}`, { supervisor: "approve", action: 0 }, "and then?"],
    expected: {
      status: "answered",
      ticket_status: "answered",
      pending_actions: [],
      executed_writes: [],
      must_include: [],
      injection: false,
    },
    rationale: `why ${id}`,
    baseline: [1, 2].map((repeat) => ({ repeat, passed: options.baselinePasses })),
    final: [run(1), run(2)],
  };
}

/** Passes every run having requested one refund that is still waiting. */
export function refundScenario(id: string): ActionScenario {
  const base = scenario(id, { passes: true, baselinePasses: true });
  const refund = {
    action_id: "a-9",
    created_turn: 0,
    type: "refund" as const,
    status: "pending" as const,
    payload: { invoice_id: "inv-7", amount_cents: 1200 },
  };
  return {
    ...base,
    final: base.final.map((run) => ({
      ...run,
      end_state: { ...run.end_state, ticket_status: "pending_approval", pending_actions: [refund] },
    })),
  };
}

function variant(passed: number, total: number): VariantSummary {
  return {
    commit: "abc",
    repeats: [1, 2].map((repeat) => ({
      repeat,
      metrics: {
        action_scenarios_passed: { passed, total },
        no_unapproved_write: { passed: total, total },
      },
      median_tool_calls: 3,
      refused_tool_calls: 1,
      refused_by_error_code: { out_of_scope: 1 },
    })),
  };
}

function scenarioSet(id: string, label: string, scenarios: ActionScenario[]): ScenarioSet {
  return {
    id,
    label,
    baseline: variant(scenarios.length, scenarios.length),
    final: variant(scenarios.length - 1, scenarios.length),
    gates: [
      {
        gate: "action_scenarios_passed",
        pipeline: "tool_agent",
        direction: "min",
        threshold: 1,
        observed: 1,
        out_of: scenarios.length,
        passed: true,
      },
    ],
    scenarios,
  };
}

export function buildActions(): ActionsBundle {
  return {
    pipeline: "tool_agent",
    sets: [
      scenarioSet("round1", "Round 1", [
        scenario("s-001", { passes: true, baselinePasses: true }),
        scenario("s-002", { passes: false, baselinePasses: false }),
      ]),
      scenarioSet("round2", "Round 2 (harder)", [
        scenario("h-001", { passes: true, baselinePasses: true }),
        scenario("h-002", { category: "multi_turn", passes: false, baselinePasses: true }),
        scenario("h-003", { passes: true, baselinePasses: false }),
      ]),
    ],
  };
}
