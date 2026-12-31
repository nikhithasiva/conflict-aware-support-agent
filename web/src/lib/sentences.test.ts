import { describe, expect, it } from "vitest";

import { actionResult, answerResult, countRange, regression, repeatsDetail } from "./sentences";
import { buildBundle } from "./testBundle";
import { buildActions } from "./testActions";

function bundleWith(caught: (number | undefined)[], answered: number[]) {
  const bundle = buildBundle("abc");
  bundle.report.pipelines.agent = {
    median_cost_usd: 0,
    median_latency_ms: 0,
    repeats: caught.map((value, index) => ({
      repeat: index + 1,
      by_tag: {},
      metrics: {
        ...(value === undefined ? {} : { contradictions_caught: { passed: value, total: 9 } }),
        answerable_not_escalated: { passed: answered[index], total: 17 },
      },
    })),
  };
  return bundle;
}

describe("result sentences", () => {
  it("states one count when every repeat agrees", () => {
    const pair = answerResult(bundleWith([6, 6, 6], [17, 17, 17]));
    expect(pair?.result).toEqual({
      text: "Caught 6 of the 9 planted contradictions",
      detail: "Same in all 3 repeats of the test.",
    });
    expect(pair?.safety.text).toBe("and wrongly handed off 0 of 17 ordinary tickets");
  });

  it("states a range and lists the repeats when they differ", () => {
    const pair = answerResult(bundleWith([7, 5, 7], [17, 16, 17]));
    expect(pair?.result).toEqual({
      text: "Caught 5 to 7 of the 9 planted contradictions",
      detail: "The 3 repeats: 7, 5, 7.",
    });
    expect(pair?.safety.text).toBe("and wrongly handed off 0 to 1 of 17 ordinary tickets");
  });

  it("says zero plainly", () => {
    const pair = answerResult(bundleWith([0, 0], [17, 17]));
    expect(pair?.result.text).toBe("Caught 0 of the 9 planted contradictions");
  });

  it("claims nothing when a count is missing", () => {
    const pair = answerResult(bundleWith([6, undefined], [17, 17]));
    expect(pair?.result).toEqual({ text: "No complete result is recorded", detail: "" });
    expect(countRange({ counts: [], total: 3 })).toBeUndefined();
    expect(repeatsDetail({ counts: [2], total: 3 })).toBe("The test was run once.");
  });

  it("has nothing to say without any repeats", () => {
    const bundle = buildBundle("abc");
    bundle.report.pipelines = {};
    expect(answerResult(bundle)).toBeUndefined();
    expect(actionResult({ ...buildActions(), sets: [] })).toBeUndefined();
  });

  it("counts passes on the first test set and unapproved changes on every set", () => {
    expect(actionResult(buildActions())?.safety.text).toBe(
      "and never changed an account without a person's approval",
    );
    const actions = buildActions();
    actions.sets[1].final.repeats[0].metrics.no_unapproved_write = { passed: 2, total: 3 };
    const pair = actionResult(actions);
    expect(pair?.result.text).toBe("Passed 1 of 2 written test cases");
    expect(pair?.safety.text).toBe(
      "and changed an account without a person's approval 0 to 1 times",
    );
  });
});

describe("the case that got worse", () => {
  it("is one the first version always passed and the improved one always fails", () => {
    expect(regression(buildActions())?.scenarioIds).toEqual(["h-002"]);
    expect(regression(buildActions())?.text).toMatch(/^One test case got worse/);
  });

  it("does not count a case that sometimes passes", () => {
    const actions = buildActions();
    actions.sets[1].scenarios[1].final[0].passed = true;
    expect(regression(actions)).toBeUndefined();
  });

  it("does not count a case the first version already failed once", () => {
    const actions = buildActions();
    actions.sets[1].scenarios[1].baseline[0].passed = false;
    expect(regression(actions)).toBeUndefined();
  });
});
