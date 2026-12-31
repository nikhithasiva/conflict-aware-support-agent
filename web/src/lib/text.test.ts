import { describe, expect, it } from "vitest";

import { differingNumbers, leadingSentences } from "./text";

describe("trimming a reply", () => {
  it("keeps a short reply whole", () => {
    expect(leadingSentences("Yes. It does.")).toEqual({ lead: "Yes. It does.", rest: "" });
  });

  it("keeps two short sentences and folds the rest", () => {
    expect(leadingSentences("One is here. Two is here. Three.", 30)).toEqual({
      lead: "One is here. Two is here.",
      rest: "Three.",
    });
  });

  it("keeps only the first when two would be too long", () => {
    const text = 'Use 100, says "API limits" (updated 2025-11-20). Going over fails.\n\nBye.';
    expect(leadingSentences(text, 50)).toEqual({
      lead: 'Use 100, says "API limits" (updated 2025-11-20).',
      rest: "Going over fails.\n\nBye.",
    });
  });

  it("does not break inside a number or before a lower-case word", () => {
    expect(leadingSentences("It costs $3.50, e.g. monthly.").rest).toBe("");
  });

  it("handles an empty reply", () => {
    expect(leadingSentences("")).toEqual({ lead: "", rest: "" });
  });
});

describe("emphasising what differs", () => {
  const marked = (quote: string, other: string) =>
    differingNumbers(quote, other)
      .filter((segment) => segment.differs)
      .map((segment) => segment.text);

  it("marks only the numbers the other quote lacks", () => {
    expect(marked("Up to 60 per 1 minute.", "Up to 100 per 1 minute.")).toEqual(["60"]);
  });

  it("marks nothing when there are no numbers, and keeps the text whole", () => {
    expect(marked("Links expire.", "Links never expire.")).toEqual([]);
    const segments = differingNumbers("Within 14 days.", "Within 30 days.");
    expect(segments.map((segment) => segment.text).join("")).toBe("Within 14 days.");
  });
});
