import { describe, expect, it } from "vitest";

import type {
  BundleRun,
  CheckOutput,
  FixListEntry,
  PipelineResult,
  Ticket,
  WebBundle,
} from "../types/WebBundle";
import {
  articleTitle,
  claimsFlaggedFirst,
  defaultTicketId,
  falseEscalationCount,
  filterTickets,
  findResult,
  groupCounts,
  matchesExpected,
  metricCellText,
  metricKeys,
  metricLabel,
  repeatNumbers,
  sortFixList,
} from "./bundle";

function ticket(id: string, group: Ticket["group"]): Ticket {
  return {
    id,
    text: "text",
    category: "billing",
    expected_action: "answer",
    conflict_id: null,
    expected_articles: [],
    must_include: [],
    split: "test",
    group,
  };
}

function fixEntry(hits: number, latest: string): FixListEntry {
  return {
    pair: { article_a: "a", article_b: "b" },
    ticket_ids: [],
    hits,
    likely_stale: null,
    is_planted_pair: true,
    latest_updated: latest,
  };
}

describe("metrics", () => {
  it("counts false escalations as total minus passed", () => {
    expect(falseEscalationCount({ passed: 23, total: 26 })).toBe(3);
    expect(metricCellText("answerable_not_escalated", { passed: 23, total: 26 })).toBe("3/26");
    expect(metricCellText("near_conflict_not_escalated", { passed: 6, total: 6 })).toBe("0/6");
  });

  it("shows other metrics as passed over total", () => {
    expect(metricCellText("contradictions_caught", { passed: 9, total: 10 })).toBe("9/10");
    expect(metricCellText("contradictions_caught", undefined)).toBe("n/a");
  });

  it("labels known keys and falls back to the raw key", () => {
    expect(metricLabel("answerable_not_escalated")).toBe("False escalations");
    expect(metricLabel("near_conflict_not_escalated")).toBe("False escalations on near-conflicts");
    expect(metricLabel("brand_new_metric")).toBe("brand_new_metric");
  });

  it("lists known keys first then unknown keys", () => {
    const bundle = {
      report: {
        pipelines: {
          agent: {
            repeats: [
              {
                repeat: 1,
                metrics: {
                  zzz: { passed: 1, total: 2 },
                  routing_accuracy: { passed: 1, total: 2 },
                  contradictions_caught: { passed: 1, total: 2 },
                },
                by_tag: {},
              },
            ],
          },
        },
      },
    } as unknown as WebBundle;
    expect(metricKeys(bundle)).toEqual(["contradictions_caught", "routing_accuracy", "zzz"]);
  });
});

describe("fix list ordering", () => {
  it("sorts by hits descending then latest_updated descending without mutating", () => {
    const input = [fixEntry(1, "2026-01-01"), fixEntry(3, "2025-01-01"), fixEntry(1, "2026-03-01")];
    const sorted = sortFixList(input);
    expect(sorted.map((entry) => [entry.hits, entry.latest_updated])).toEqual([
      [3, "2025-01-01"],
      [1, "2026-03-01"],
      [1, "2026-01-01"],
    ]);
    expect(input[0].hits).toBe(1);
  });
});

describe("tickets", () => {
  const tickets = [ticket("a", "clean"), ticket("b", "conflict"), ticket("c", "clean")];

  it("counts and filters by group", () => {
    expect(groupCounts(tickets)).toEqual({
      all: 3,
      conflict: 1,
      near_conflict: 0,
      clean: 2,
      no_coverage: 0,
    });
    expect(filterTickets(tickets, "clean").map((item) => item.id)).toEqual(["a", "c"]);
    expect(filterTickets(tickets, "all")).toHaveLength(3);
  });

  it("defaults to the first conflict ticket", () => {
    expect(defaultTicketId(tickets)).toBe("b");
    expect(defaultTicketId([ticket("x", "clean")])).toBe("x");
    expect(defaultTicketId([])).toBeUndefined();
  });
});

describe("lookups", () => {
  const result = { ticket_id: "t1", pipeline: "agent", action: "answer" } as PipelineResult;
  const runs: BundleRun[] = [
    { pipeline: "agent", repeat: 2, results: [result] },
    { pipeline: "plain", repeat: 1, results: [] },
  ];

  it("finds a result by pipeline, repeat and ticket", () => {
    expect(findResult(runs, "agent", 2, "t1")).toBe(result);
    expect(findResult(runs, "agent", 1, "t1")).toBeUndefined();
    expect(findResult(runs, "plain", 1, "t1")).toBeUndefined();
  });

  it("lists distinct sorted repeats", () => {
    expect(repeatNumbers(runs)).toEqual([1, 2]);
  });

  it("falls back to the id for unknown articles", () => {
    const articles = [{ id: "a", title: "Title", category: "billing" as const, updated: "2026-01-01" }];
    expect(articleTitle(articles, "a")).toBe("Title");
    expect(articleTitle(articles, "missing")).toBe("missing");
  });

  it("compares action to the ticket's expected action", () => {
    expect(matchesExpected(result, ticket("t1", "clean"))).toBe(true);
    expect(matchesExpected({ ...result, action: "escalate_conflict" }, ticket("t1", "clean"))).toBe(
      false,
    );
  });
});

describe("claimsFlaggedFirst", () => {
  const check: CheckOutput = {
    verdict: "conflict",
    claims: [
      { article_id: "c", quote: "q", claim: "other" },
      { article_id: "a", quote: "q", claim: "first" },
      { article_id: "b", quote: "q", claim: "second" },
    ],
  };

  it("puts flagged-pair claims first and keeps the rest", () => {
    const ordered = claimsFlaggedFirst(check, { article_a: "a", article_b: "b" });
    expect(ordered.map((claim) => claim.article_id)).toEqual(["a", "b", "c"]);
  });

  it("keeps order without a flagged pair", () => {
    expect(claimsFlaggedFirst(check, null).map((claim) => claim.article_id)).toEqual(["c", "a", "b"]);
  });
});

describe("metricLabel", () => {
  it("labels the quotes_verbatim diagnostic", () => {
    expect(metricLabel("quotes_verbatim")).toBe("Quotes verbatim (diagnostic)");
  });

  it("falls back to the raw key for unknown metrics", () => {
    expect(metricLabel("some_new_metric")).toBe("some_new_metric");
  });
});
