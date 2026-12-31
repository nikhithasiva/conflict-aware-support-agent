import { describe, expect, it } from "vitest";

import { contradictionStory, refundStory } from "./story";
import { buildActions, refundScenario } from "./testActions";
import { buildBundle } from "./testBundle";

describe("worked examples", () => {
  it("tells the contradiction with both quotes and both replies", () => {
    const story = contradictionStory(buildBundle("abc"));
    expect(story?.quotes.map((quote) => [quote.title, quote.updated])).toEqual([
      ["Refunds policy", "2024-01-05"],
      ["Billing FAQ", "2025-03-09"],
    ]);
    expect(story?.plainReply).toBe("plain reply for run 1");
    expect(story?.agentReply).toBe("agent reply for run 1");
  });

  it("has no contradiction story when no ticket fits the rule", () => {
    const bundle = buildBundle("abc");
    bundle.runs = bundle.runs.filter((run) => run.pipeline !== "plain");
    expect(contradictionStory(bundle)).toBeUndefined();
  });

  it("needs quotes from two different articles", () => {
    const bundle = buildBundle("abc");
    for (const run of bundle.runs) {
      for (const result of run.results) {
        for (const claim of result.check?.claims ?? []) claim.article_id = "art-a";
      }
    }
    expect(contradictionStory(bundle)).toBeUndefined();
  });

  it("tells the refund that is waiting, or nothing", () => {
    const actions = buildActions();
    expect(refundStory(actions)).toBeUndefined();
    actions.sets[0].scenarios.push(refundScenario("s-010"));
    expect(refundStory(actions)?.message).toBe("question from s-010");
    expect(refundStory(actions)?.request.status).toBe("pending");
  });
});
