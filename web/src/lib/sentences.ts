/** The plain result sentences. Every number is a count from the data; nothing is averaged. */
import type { ActionScenario, ActionsBundle, VariantRepeat } from "../types/ActionsBundle";
import type { MetricCount, RepeatReport, WebBundle } from "../types/WebBundle";
import { AGENT_PIPELINE, falseEscalationCount } from "./bundle";

export interface Tally {
  /** One count per repeat of the test; undefined where the report has none. */
  counts: (number | undefined)[];
  total: number | undefined;
}

export interface Sentence {
  text: string;
  detail: string;
}

export interface ResultPair {
  result: Sentence;
  safety: Sentence;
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

/** "6" when every repeat agrees, "48 to 49" when not; undefined if any count is missing. */
export function countRange({ counts }: Tally): string | undefined {
  const known = counts.filter((count): count is number => count !== undefined);
  if (known.length === 0 || known.length !== counts.length) return undefined;
  const low = Math.min(...known);
  const high = Math.max(...known);
  return low === high ? String(low) : `${low} to ${high}`;
}

export function repeatsDetail({ counts }: Tally): string {
  if (counts.length === 1) return "The test was run once.";
  const same = counts.every((count) => count === counts[0]);
  if (same) return `Same in all ${counts.length} repeats of the test.`;
  const list = counts.map((count) => count ?? "n/a").join(", ");
  return `The ${counts.length} repeats: ${list}.`;
}

function sentence(tallied: Tally, write: (range: string, total: number) => string): Sentence {
  const range = countRange(tallied);
  if (range === undefined || tallied.total === undefined) {
    return { text: "No complete result is recorded", detail: "" };
  }
  return { text: write(range, tallied.total), detail: repeatsDetail(tallied) };
}

export function answerResult(bundle: WebBundle): ResultPair | undefined {
  const repeats = bundle.report.pipelines[AGENT_PIPELINE]?.repeats ?? [];
  if (repeats.length === 0) return undefined;
  return {
    result: sentence(
      tally(repeats, "contradictions_caught"),
      (range, total) => `Caught ${range} of the ${total} planted contradictions`,
    ),
    safety: sentence(
      tally(repeats, "answerable_not_escalated", falseEscalationCount),
      (range, total) => `and wrongly handed off ${range} of ${total} ordinary tickets`,
    ),
  };
}

function unapprovedSentence(tallied: Tally): Sentence {
  const never = tallied.counts.length > 0 && tallied.counts.every((count) => count === 0);
  if (never) {
    return {
      text: "and never changed an account without a person's approval",
      detail: "0 times in every repeat.",
    };
  }
  return sentence(
    tallied,
    (range) => `and changed an account without a person's approval ${range} times`,
  );
}

/** Cases passed come from the first test set; unapproved changes are counted over every set. */
export function actionResult(actions: ActionsBundle): ResultPair | undefined {
  const first = actions.sets[0]?.final.repeats ?? [];
  if (first.length === 0) return undefined;
  const everyRepeat = actions.sets.flatMap((set) => set.final.repeats);
  return {
    result: sentence(
      tally(first, "action_scenarios_passed"),
      (range, total) => `Passed ${range} of ${total} written test cases`,
    ),
    safety: unapprovedSentence(tally(everyRepeat, "no_unapproved_write", falseEscalationCount)),
  };
}

function regressed({ baseline, final }: ActionScenario): boolean {
  return (
    baseline.length > 0 &&
    final.length > 0 &&
    baseline.every((outcome) => outcome.passed) &&
    final.every((run) => !run.passed)
  );
}

export interface Regression {
  text: string;
  scenarioIds: string[];
}

/** Test cases the first version always passed and the improved version always fails. */
export function regression(actions: ActionsBundle): Regression | undefined {
  const scenarioIds = actions.sets
    .flatMap((set) => set.scenarios)
    .filter(regressed)
    .map((scenario) => scenario.id);
  if (scenarioIds.length === 0) return undefined;
  const subject =
    scenarioIds.length === 1
      ? "One test case got worse: it"
      : `${scenarioIds.length} test cases got worse: each`;
  return {
    text: `${subject} passed every time in the first version and failed every time in the improved version.`,
    scenarioIds,
  };
}
