/** The counts behind the Overview cards, one entry per run. Nothing is averaged. */
import type { ActionsBundle, ScenarioSet, VariantRepeat } from "../types/ActionsBundle";
import type { MetricCount, RepeatReport, WebBundle } from "../types/WebBundle";
import { AGENT_PIPELINE, PLAIN_PIPELINE, falseEscalationCount } from "./bundle";

export interface Tally {
  /** One count per run; undefined where the report has none. */
  counts: (number | undefined)[];
  total: number | undefined;
}

function tally(
  repeats: (RepeatReport | VariantRepeat)[],
  key: string,
  count: (metric: MetricCount) => number = (metric) => metric.passed,
): Tally {
  const metrics = repeats.map((repeat) => repeat.metrics[key]);
  return {
    counts: metrics.map((metric) => (metric ? count(metric) : undefined)),
    total: metrics.find((metric) => metric !== undefined)?.total,
  };
}

export function countList({ counts }: Tally): string {
  return counts.map((count) => count ?? "n/a").join(", ");
}

/** True only when every run has a count and it is zero. */
export function allZero({ counts }: Tally): boolean {
  return counts.length > 0 && counts.every((count) => count === 0);
}

export interface AnswerSummary {
  runs: number;
  caught: Tally;
  plainCaught: Tally;
  wronglyHandedOver: Tally;
  bothSentencesFound: Tally;
}

export function answerSummary(bundle: WebBundle): AnswerSummary | undefined {
  const agent = bundle.report.pipelines[AGENT_PIPELINE]?.repeats ?? [];
  if (agent.length === 0) return undefined;
  const plain = bundle.report.pipelines[PLAIN_PIPELINE]?.repeats ?? [];
  return {
    runs: agent.length,
    caught: tally(agent, "contradictions_caught"),
    plainCaught: tally(plain, "contradictions_caught"),
    wronglyHandedOver: tally(agent, "answerable_not_escalated", falseEscalationCount),
    bothSentencesFound: tally(agent, "both_quotes_retrieved"),
  };
}

/** Whether, in every run, the agent caught as many as search gave it both sentences for. */
export function searchSetsTheCeiling({ caught, bothSentencesFound }: AnswerSummary): boolean {
  return caught.counts.every(
    (count, run) =>
      count !== undefined &&
      count === bothSentencesFound.counts[run] &&
      count < (caught.total ?? 0),
  );
}

export interface RoundSummary {
  id: string;
  label: string;
  passed: Tally;
  unapproved: Tally;
}

function roundSummary({ id, label, final }: ScenarioSet): RoundSummary {
  return {
    id,
    label,
    passed: tally(final.repeats, "action_scenarios_passed"),
    unapproved: tally(final.repeats, "no_unapproved_write", falseEscalationCount),
  };
}

export function actionSummary(actions: ActionsBundle): RoundSummary[] {
  return actions.sets.map(roundSummary);
}
