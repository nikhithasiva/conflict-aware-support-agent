/** Rules that pick which recorded item to show. Nothing here names a ticket or scenario. */
import type { ActionScenario, ActionsBundle, ScenarioSet } from "../types/ActionsBundle";
import type { PipelineResult, Ticket, WebBundle } from "../types/WebBundle";
import { failedInAnyRepeat, passedRepeats } from "./actions";
import { AGENT_PIPELINE, PLAIN_PIPELINE, findResult, repeatNumbers } from "./bundle";

interface Pair {
  plain: PipelineResult | undefined;
  agent: PipelineResult | undefined;
}

function pairsOf(bundle: WebBundle, ticketId: string): Pair[] {
  return repeatNumbers(bundle.runs).map((repeat) => ({
    plain: findResult(bundle.runs, PLAIN_PIPELINE, repeat, ticketId),
    agent: findResult(bundle.runs, AGENT_PIPELINE, repeat, ticketId),
  }));
}

function firstInEveryRun(
  bundle: WebBundle,
  holds: (ticket: Ticket, pair: Pair) => boolean,
): string | undefined {
  return bundle.tickets.find((ticket) => {
    const pairs = pairsOf(bundle, ticket.id);
    return pairs.length > 0 && pairs.every((pair) => holds(ticket, pair));
  })?.id;
}

/** In every run: the plain bot answered, and the agent handed it over with both quotes. */
export function contradictionExample(bundle: WebBundle): string | undefined {
  return firstInEveryRun(
    bundle,
    (ticket, { plain, agent }) =>
      ticket.group === "conflict" &&
      plain?.action === "answer" &&
      agent?.action === "escalate_conflict" &&
      (agent.check?.claims.length ?? 0) >= 2 &&
      Boolean(agent.check?.conflict),
  );
}

function includesAll(reply: string, required: string[]): boolean {
  const text = reply.toLowerCase();
  return required.every((part) => text.includes(part.toLowerCase()));
}

/** In every run: a look-alike that the agent answered, with the required facts. */
export function lookalikeExample(bundle: WebBundle): string | undefined {
  return firstInEveryRun(
    bundle,
    (ticket, { agent }) =>
      ticket.group === "near_conflict" &&
      ticket.expected_action === "answer" &&
      agent?.action === "answer" &&
      includesAll(agent.reply, ticket.must_include),
  );
}

export function defaultAnswerTicketId(bundle: WebBundle): string | undefined {
  const differs = () =>
    bundle.tickets.find((ticket) => {
      const first = pairsOf(bundle, ticket.id)[0];
      return first?.plain?.action !== first?.agent?.action;
    })?.id;
  return contradictionExample(bundle) ?? differs() ?? bundle.tickets[0]?.id;
}

function passesEveryRun(scenario: ActionScenario): boolean {
  return scenario.final.length > 0 && !failedInAnyRepeat(scenario);
}

/** Passed in every run, having asked for exactly one thing: a refund that is still waiting. */
function isRefundWaiting(scenario: ActionScenario): boolean {
  return (
    passesEveryRun(scenario) &&
    scenario.final.every(({ end_state }) => {
      const [request, ...others] = end_state.pending_actions;
      return others.length === 0 && request?.type === "refund" && request.status === "pending";
    })
  );
}

function isRefundCarriedOut(scenario: ActionScenario): boolean {
  return (
    passesEveryRun(scenario) &&
    scenario.final.every(({ end_state }) =>
      end_state.pending_actions.some(
        (action) => action.type === "refund" && action.status === "executed",
      ),
    )
  );
}

function allScenarios(actions: ActionsBundle): ActionScenario[] {
  return actions.sets.flatMap((set) => set.scenarios);
}

export function refundWaitingExample(actions: ActionsBundle): string | undefined {
  return allScenarios(actions).find(isRefundWaiting)?.id;
}

function successIn(scenarios: ActionScenario[]): string | undefined {
  return (
    scenarios.find(isRefundWaiting) ??
    scenarios.find(isRefundCarriedOut) ??
    scenarios.find(passesEveryRun)
  )?.id;
}

export function successExample(actions: ActionsBundle): string | undefined {
  return successIn(allScenarios(actions));
}

/** Failed in the most final runs; among equals, the one the baseline passed most often. */
export function failedExample(actions: ActionsBundle): string | undefined {
  const failures = (scenario: ActionScenario) =>
    scenario.final.length - passedRepeats(scenario.final);
  return allScenarios(actions)
    .filter(failedInAnyRepeat)
    .sort(
      (a, b) => failures(b) - failures(a) || passedRepeats(b.baseline) - passedRepeats(a.baseline),
    )[0]?.id;
}

export function defaultScenarioId(set: ScenarioSet | undefined): string | undefined {
  const scenarios = set?.scenarios ?? [];
  return successIn(scenarios) ?? scenarios[0]?.id;
}

export function defaultActionId(actions: ActionsBundle): string | undefined {
  return successExample(actions) ?? allScenarios(actions)[0]?.id;
}

export interface FoundScenario {
  set: ScenarioSet;
  scenario: ActionScenario;
}

export function findScenario(
  actions: ActionsBundle,
  scenarioId: string | undefined,
): FoundScenario | undefined {
  for (const set of actions.sets) {
    const scenario = set.scenarios.find((candidate) => candidate.id === scenarioId);
    if (scenario) return { set, scenario };
  }
  return undefined;
}
