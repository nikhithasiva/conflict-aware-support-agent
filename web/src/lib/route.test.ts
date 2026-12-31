import { describe, expect, it } from "vitest";

import { formatHash, parseHash } from "./route";
import type { TabName } from "./route";

const TABS: TabName[] = ["overview", "answers", "results"];

describe("hash routes", () => {
  it("round-trips a tab and item", () => {
    const route = { tab: "answers" as const, item: "t 1/2" };
    expect(parseHash(formatHash(route), TABS)).toEqual(route);
  });

  it("falls back to the overview for unknown or unavailable tabs", () => {
    expect(parseHash("", TABS)).toEqual({ tab: "overview" });
    expect(parseHash("#live", TABS)).toEqual({ tab: "overview" });
    expect(parseHash("#nonsense/x", TABS)).toEqual({ tab: "overview" });
  });

  it("ignores a malformed item", () => {
    expect(parseHash("#answers/%E0%A4%A", TABS)).toEqual({ tab: "answers" });
  });
});
