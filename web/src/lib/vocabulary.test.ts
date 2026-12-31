import { describe, expect, it } from "vitest";

import {
  GROUP_WORDING,
  OUTCOME_LABELS,
  firstWords,
  gateLabel,
  graderLabel,
  metricWording,
  orderedMetricKeys,
  pipelineLabel,
  setName,
  toolLabel,
} from "./vocabulary";

describe("vocabulary", () => {
  it("says the project terms in everyday words and keeps the term", () => {
    expect(GROUP_WORDING.near_conflict.label).toBe("Looks contradictory but is not");
    expect(GROUP_WORDING.near_conflict.term).toBe("near-conflict");
    expect(OUTCOME_LABELS.escalate_no_coverage).toBe(
      "Handed to a person — no article covers this",
    );
    expect(toolLabel("list_invoices")).toBe("Looked up the customer's invoices");
    expect(graderLabel("no_unapproved_write")).toBe("Nothing was changed without approval");
    expect(metricWording("answerable_not_escalated").term).toBe("false escalations");
    expect(metricWording("both_quotes_retrieved").label).toBe(
      "Search found both conflicting sentences",
    );
  });

  it("names the two test sets in plain words and keeps an unknown label", () => {
    expect(setName({ id: "round1", label: "Round 1" })).toBe("First test set");
    expect(setName({ id: "round2", label: "Round 2 (harder)" })).toBe("Harder test set");
    expect(setName({ id: "round3", label: "Round 3" })).toBe("Round 3");
    expect(pipelineLabel("plain")).toBe("Ordinary bot");
  });

  it("falls back to the raw key for anything unknown", () => {
    expect(toolLabel("new_tool")).toBe("new_tool");
    expect(graderLabel("new_grader")).toBe("new_grader");
    expect(metricWording("new_metric")).toEqual({ label: "new_metric" });
    expect(gateLabel("new_gate")).toBe("new_gate");
    expect(pipelineLabel("new_pipeline")).toBe("new_pipeline");
  });

  it("orders known metrics first", () => {
    expect(orderedMetricKeys(["zzz", "routing_accuracy", "contradictions_caught"])).toEqual([
      "contradictions_caught",
      "routing_accuracy",
      "zzz",
    ]);
  });

  it("cuts a title at a word boundary", () => {
    expect(firstWords("short one")).toBe("short one");
    expect(firstWords("alpha beta gamma", 12)).toBe("alpha beta…");
    expect(firstWords("first line\nsecond")).toBe("first line");
  });
});
