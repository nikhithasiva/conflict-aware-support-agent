import type { Action, PipelineResult, TraceEvent, WebBundle } from "../types/WebBundle";

export const CONFLICT_TICKET_ID = "tk-conflict";
export const CLEAN_TICKET_ID = "tk-clean";
export const LOOKALIKE_TICKET_ID = "tk-lookalike";

export function traceEvent(traceId: string): TraceEvent {
  return {
    trace_id: traceId,
    step: "check",
    input: { a: 1 },
    output: "ok",
    duration_ms: 10,
    input_tokens: 1,
    output_tokens: 1,
    cost_usd: 0.001,
    cache_hit: false,
    attempt: 1,
    status: "ok",
    error: null,
  };
}

export function resultFor(
  pipeline: string,
  ticketId: string,
  repeat: number,
  action: Action,
  reply: string,
): PipelineResult {
  const isConflict = action === "escalate_conflict";
  return {
    pipeline,
    ticket_id: ticketId,
    category: "billing",
    action,
    reply,
    citations: [],
    internal_note: null,
    retrieved: [],
    check: isConflict
      ? {
          verdict: "conflict",
          claims: [
            { article_id: "art-a", quote: "Refunds within 14 days.", claim: "14 day window" },
            { article_id: "art-b", quote: "Refunds within 30 days.", claim: "30 day window" },
          ],
          conflict: {
            kind: "numeric",
            explanation: "The two articles give different windows.",
            likely_stale: "art-a",
          },
        }
      : null,
    flagged_pair: isConflict ? { article_a: "art-a", article_b: "art-b" } : null,
    status: "completed",
    trace_id: `${pipeline}-${ticketId}-r${repeat}`,
  };
}

export function buildBundle(commit: string, options: { lookalike?: boolean } = {}): WebBundle {
  const ticketBase = {
    text: "Ticket text",
    category: "billing" as const,
    conflict_id: null,
    expected_articles: [],
    must_include: [],
    split: "test" as const,
  };
  const results = (pipeline: string, repeat: number): PipelineResult[] => [
    resultFor(
      pipeline,
      CONFLICT_TICKET_ID,
      repeat,
      pipeline === "agent" ? "escalate_conflict" : "answer",
      `${pipeline} reply for run ${repeat}`,
    ),
    resultFor(pipeline, CLEAN_TICKET_ID, repeat, "answer", `${pipeline} clean reply ${repeat}`),
    ...(options.lookalike
      ? [resultFor(pipeline, LOOKALIKE_TICKET_ID, repeat, "answer", `${pipeline} look-alike reply`)]
      : []),
  ];
  const repeatReport = (repeat: number) => ({
    repeat,
    metrics: { quotes_verbatim: { passed: 1, total: 1 } },
    by_tag: {},
  });
  const pipelineReport = {
    repeats: [repeatReport(1), repeatReport(2)],
    median_cost_usd: 0.01,
    median_latency_ms: 100,
  };
  return {
    product_name: "Test product",
    tickets: [
      { ...ticketBase, id: CLEAN_TICKET_ID, expected_action: "answer", group: "clean" },
      { ...ticketBase, id: CONFLICT_TICKET_ID, expected_action: "escalate_conflict", group: "conflict" },
      ...(options.lookalike
        ? [
            {
              ...ticketBase,
              id: LOOKALIKE_TICKET_ID,
              expected_action: "answer" as const,
              group: "near_conflict" as const,
            },
          ]
        : []),
    ],
    articles: [
      { id: "art-a", title: "Refunds policy", category: "refunds", updated: "2024-01-05" },
      { id: "art-b", title: "Billing FAQ", category: "billing", updated: "2025-03-09" },
    ],
    runs: ["plain", "agent"].flatMap((pipeline) =>
      [1, 2].map((repeat) => ({ pipeline, repeat, results: results(pipeline, repeat) })),
    ),
    traces: {
      [`agent-${CONFLICT_TICKET_ID}-r1`]: [traceEvent(`agent-${CONFLICT_TICKET_ID}-r1`)],
    },
    fix_list: [],
    report: {
      commit,
      split: "test",
      test_runs_so_far: 0,
      pipelines: { plain: pipelineReport, agent: pipelineReport },
      gates: [],
      failed_cases: [],
    },
  };
}
