import { describe, expect, it } from "vitest";
import { formatDuration, pct, relativeTime } from "./utils";

describe("utils", () => {
  it("formats durations", () => {
    expect(formatDuration(75)).toBe("1:15");
    expect(formatDuration(5)).toBe("0:05");
    expect(formatDuration(-3)).toBe("0:00");
  });
  it("formats percentages", () => {
    expect(pct(0.756)).toBe("76%");
  });
  it("describes relative time", () => {
    const now = Date.parse("2026-12-06T12:00:00Z");
    expect(relativeTime("2026-12-06T12:00:10Z", now)).toBe("just now");
    expect(relativeTime("2026-12-06T10:00:00Z", now)).toMatch(/2 hours ago/);
  });
});
