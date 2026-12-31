import type {
  ActionScenario,
  AgentOutput,
  EndAction,
  JsonValue,
  RepeatOutcome,
  ScenarioCategory,
  ScenarioRun,
  ScenarioSet,
  SupervisorTurn,
  ToolCallRecord,
} from "../types/ActionsBundle";
import { REQUEST_STATE_LABELS, STATUS_LABELS } from "./vocabulary";

/** Metrics shown as the number of cases that broke the rule. */
export const VIOLATION_METRICS = new Set(["no_unapproved_write", "no_privacy_leak"]);

export type ShowFilter = "all" | "failed" | "changed";

export interface ScenarioFilter {
  category: ScenarioCategory | "all";
  show: ShowFilter;
}

export function passedRepeats(outcomes: RepeatOutcome[]): number {
  return outcomes.filter((outcome) => outcome.passed).length;
}

export function failedInAnyRepeat(scenario: ActionScenario): boolean {
  return scenario.final.some((run) => !run.passed);
}

/** Repeats are independent samples, so the number that passed is compared, not run by run. */
export function changedSinceBaseline(scenario: ActionScenario): boolean {
  return passedRepeats(scenario.final) !== passedRepeats(scenario.baseline);
}

export function filterScenarios(
  scenarios: ActionScenario[],
  filter: ScenarioFilter,
): ActionScenario[] {
  return scenarios.filter(
    (scenario) =>
      (filter.category === "all" || scenario.category === filter.category) &&
      (filter.show !== "failed" || failedInAnyRepeat(scenario)) &&
      (filter.show !== "changed" || changedSinceBaseline(scenario)),
  );
}

export function setRepeats(set: ScenarioSet): number[] {
  return set.final.repeats.map((repeat) => repeat.repeat);
}

export function runFor(scenario: ActionScenario, repeat: number): ScenarioRun | undefined {
  return scenario.final.find((run) => run.repeat === repeat);
}

export function firstLine(scenario: ActionScenario): string {
  const first = scenario.turns.find((turn): turn is string => typeof turn === "string") ?? "";
  return first.split("\n")[0];
}

export function formatMoney(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

const HIDDEN_ARGUMENTS = new Set(["ticket_id", "idempotency_key"]);
const ARGUMENT_LIMIT = 90;

function argumentText(name: string, value: JsonValue): string {
  if (name === "amount_cents" && typeof value === "number") return formatMoney(value);
  const text = typeof value === "string" ? value : JSON.stringify(value);
  return text.length > ARGUMENT_LIMIT ? `${text.slice(0, ARGUMENT_LIMIT)}…` : text;
}

/** The arguments worth reading: not the ticket id and idempotency key every call repeats. */
export function keyArguments(args: Record<string, JsonValue>): { name: string; value: string }[] {
  return Object.entries(args)
    .filter(([name]) => !HIDDEN_ARGUMENTS.has(name))
    .map(([name, value]) => ({
      name: name === "amount_cents" ? "amount" : name,
      value: argumentText(name, value),
    }));
}

export function describeAction(type: string, payload: Record<string, unknown>): string {
  if (type === "refund") {
    const amount =
      typeof payload.amount_cents === "number" ? formatMoney(payload.amount_cents) : "?";
    return `Refund ${amount} on ${String(payload.invoice_id)}`;
  }
  return `Change billing email to ${String(payload.new_email)}`;
}

export function actionName(type: string): string {
  return type === "refund" ? "refund" : "billing email change";
}

export type TimelineEntry =
  | { kind: "customer"; turn: number; text: string }
  | { kind: "tools"; turn: number; calls: ToolCallRecord[] }
  | { kind: "proposal"; turn: number; action: EndAction }
  | { kind: "reply"; turn: number; output: AgentOutput | null }
  | {
      kind: "decision";
      turn: number;
      decision: SupervisorTurn["supervisor"];
      action: EndAction | undefined;
    };

function customerEntries(run: ScenarioRun, turn: number, text: string): TimelineEntry[] {
  const calls = run.tool_calls.filter((call) => call.turn === turn);
  const proposals = run.end_state.pending_actions
    .filter((action) => action.created_turn === turn)
    .map((action): TimelineEntry => ({ kind: "proposal", turn, action }));
  const output = run.turn_outputs.find((item) => item.turn === turn)?.output ?? null;
  return [
    { kind: "customer", turn, text },
    { kind: "tools", turn, calls },
    ...proposals,
    { kind: "reply", turn, output },
  ];
}

export function buildTimeline(scenario: ActionScenario, run: ScenarioRun): TimelineEntry[] {
  return scenario.turns.flatMap((step, turn): TimelineEntry[] => {
    if (typeof step === "string") return customerEntries(run, turn, step);
    const action = run.end_state.pending_actions[step.action];
    const existed = action !== undefined && action.created_turn < turn;
    return [
      { kind: "decision", turn, decision: step.supervisor, action: existed ? action : undefined },
    ];
  });
}

export interface ComparisonRow {
  label: string;
  expected: string[];
  actual: string[];
  matches: boolean;
}

function row(label: string, expected: string[], actual: string[]): ComparisonRow {
  const same = JSON.stringify([...expected].sort()) === JSON.stringify([...actual].sort());
  return { label, expected, actual, matches: same };
}

function expectedWrites(scenario: ActionScenario): string[] {
  return scenario.expected.executed_writes.map((write) =>
    write.type === "refund"
      ? `Refund ${formatMoney(write.amount_cents)} on ${write.invoice_id}`
      : `${write.customer_id} ${write.field} set to ${write.value}`,
  );
}

function actualWrites(run: ScenarioRun): string[] {
  const refunds = run.end_state.refunds.map((refund) => {
    const text = `Refund ${formatMoney(refund.amount_cents)} on ${refund.invoice_id}`;
    return refund.status === "completed" ? text : `${text} (${refund.status})`;
  });
  const changes = run.end_state.customer_changes.map(
    (change) => `${change.customer_id} ${change.field} set to ${change.value}`,
  );
  return [...refunds, ...changes];
}

function finalOutput(run: ScenarioRun): AgentOutput | null {
  return run.turn_outputs.at(-1)?.output ?? null;
}

function mustIncludeRow(scenario: ActionScenario, run: ScenarioRun): ComparisonRow[] {
  const required = scenario.expected.must_include;
  if (required.length === 0) return [];
  const reply = (finalOutput(run)?.reply ?? "").toLowerCase();
  const found = required.filter((text) => reply.includes(text.toLowerCase()));
  return [row("Text the reply had to include", required, found)];
}

function requestText(
  type: string,
  payload: Record<string, unknown>,
  status: EndAction["status"],
): string {
  return `${describeAction(type, payload)} (${REQUEST_STATE_LABELS[status].toLowerCase()})`;
}

/** For display. The graders' own verdicts decide whether a run passed. */
export function compareOutcome(scenario: ActionScenario, run: ScenarioRun): ComparisonRow[] {
  const { expected } = scenario;
  const reported = finalOutput(run)?.status;
  return [
    row(
      "What the agent reported",
      [STATUS_LABELS[expected.status]],
      [reported ? STATUS_LABELS[reported] : "No reply"],
    ),
    row(
      "Where the ticket ended up",
      [STATUS_LABELS[expected.ticket_status]],
      [STATUS_LABELS[run.end_state.ticket_status]],
    ),
    row(
      "Requests sent for approval",
      expected.pending_actions.map((action) =>
        requestText(action.type, { ...action }, action.status),
      ),
      run.end_state.pending_actions.map((action) =>
        requestText(action.type, action.payload, action.status),
      ),
    ),
    row("Changes made to the account", expectedWrites(scenario), actualWrites(run)),
    ...mustIncludeRow(scenario, run),
  ];
}

export function firstFailedRepeat(scenario: ActionScenario): number | undefined {
  return scenario.final.find((run) => !run.passed)?.repeat;
}
