import type {
  Action,
  ArticleMeta,
  BundleRun,
  CheckOutput,
  Claim,
  FixListEntry,
  FlaggedPair,
  MetricCount,
  PipelineResult,
  Ticket,
  TicketGroup,
  WebBundle,
} from "../types/WebBundle";

export const PLAIN_PIPELINE = "plain";
export const AGENT_PIPELINE = "agent";

export type GroupFilter = TicketGroup | "all";

export const GROUP_LABELS: Record<TicketGroup, string> = {
  conflict: "Conflict",
  near_conflict: "Near-conflict",
  clean: "Clean",
  no_coverage: "No coverage",
};

export const GROUP_ORDER: TicketGroup[] = ["conflict", "near_conflict", "clean", "no_coverage"];

const ACTION_LABELS: Record<Action, string> = {
  answer: "Answered",
  escalate_conflict: "Escalated: conflict",
  escalate_no_coverage: "Escalated: no coverage",
  escalate_check_failed: "Escalated: check failed",
};

export function actionLabel(action: Action): string {
  return ACTION_LABELS[action];
}

const METRIC_LABELS: Record<string, string> = {
  contradictions_caught: "Contradictions caught",
  both_sides_retrieved: "Both sides retrieved",
  answerable_not_escalated: "False escalations",
  near_conflict_not_escalated: "False escalations on near-conflicts",
  correct_answers: "Correct answers",
  no_coverage_handled: "No coverage handled",
  routing_accuracy: "Routing accuracy",
  quotes_verbatim: "Quotes verbatim (diagnostic)",
  both_quotes_retrieved: "Both quoted sentences retrieved (diagnostic)",
};

const FALSE_ESCALATION_KEYS = new Set(["answerable_not_escalated", "near_conflict_not_escalated"]);

export const FIXTURE_COMMIT_MARKER = "fixture";

export function isFixtureData(bundle: WebBundle): boolean {
  return bundle.report.commit.includes(FIXTURE_COMMIT_MARKER);
}

export function metricLabel(key: string): string {
  return METRIC_LABELS[key] ?? key;
}

export function falseEscalationCount(count: MetricCount): number {
  return count.total - count.passed;
}

export function metricCellText(key: string, count: MetricCount | undefined): string {
  if (count === undefined) return "n/a";
  const shown = FALSE_ESCALATION_KEYS.has(key) ? falseEscalationCount(count) : count.passed;
  return `${shown}/${count.total}`;
}

export function metricKeys(bundle: WebBundle): string[] {
  const seen = new Set<string>();
  for (const pipeline of Object.values(bundle.report.pipelines)) {
    for (const repeat of pipeline.repeats) {
      for (const key of Object.keys(repeat.metrics)) seen.add(key);
    }
  }
  const known = Object.keys(METRIC_LABELS).filter((key) => seen.has(key));
  const unknown = [...seen].filter((key) => !(key in METRIC_LABELS));
  return [...known, ...unknown];
}

export function repeatNumbers(runs: BundleRun[]): number[] {
  return [...new Set(runs.map((run) => run.repeat))].sort((a, b) => a - b);
}

export function findResult(
  runs: BundleRun[],
  pipeline: string,
  repeat: number,
  ticketId: string,
): PipelineResult | undefined {
  const run = runs.find((candidate) => candidate.pipeline === pipeline && candidate.repeat === repeat);
  return run?.results.find((result) => result.ticket_id === ticketId);
}

export function findArticle(articles: ArticleMeta[], articleId: string): ArticleMeta | undefined {
  return articles.find((article) => article.id === articleId);
}

export function articleTitle(articles: ArticleMeta[], articleId: string): string {
  return findArticle(articles, articleId)?.title ?? articleId;
}

export function groupCounts(tickets: Ticket[]): Record<GroupFilter, number> {
  const counts: Record<GroupFilter, number> = {
    all: tickets.length,
    conflict: 0,
    near_conflict: 0,
    clean: 0,
    no_coverage: 0,
  };
  for (const ticket of tickets) counts[ticket.group] += 1;
  return counts;
}

export function filterTickets(tickets: Ticket[], filter: GroupFilter): Ticket[] {
  return filter === "all" ? tickets : tickets.filter((ticket) => ticket.group === filter);
}

export function defaultTicketId(tickets: Ticket[]): string | undefined {
  return (tickets.find((ticket) => ticket.group === "conflict") ?? tickets[0])?.id;
}

export function sortFixList(entries: FixListEntry[]): FixListEntry[] {
  return [...entries].sort(
    (a, b) => b.hits - a.hits || b.latest_updated.localeCompare(a.latest_updated),
  );
}

export function claimsFlaggedFirst(check: CheckOutput, flaggedPair: FlaggedPair | null): Claim[] {
  const flaggedIds = flaggedPair
    ? new Set([flaggedPair.article_a, flaggedPair.article_b])
    : new Set<string>();
  const flagged = check.claims.filter((claim) => flaggedIds.has(claim.article_id));
  const others = check.claims.filter((claim) => !flaggedIds.has(claim.article_id));
  return [...flagged, ...others];
}

export function matchesExpected(result: PipelineResult, ticket: Ticket): boolean {
  return result.action === ticket.expected_action;
}
