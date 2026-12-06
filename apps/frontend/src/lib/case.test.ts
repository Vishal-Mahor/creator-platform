import { describe, expect, it } from "vitest";
import { toCamel, toSnake } from "./case";

describe("case conversion", () => {
  it("converts nested keys both ways", () => {
    const api = { access_token: "x", items: [{ scheduled_at: "t", inner_value: { deep_key: 1 } }] };
    const ui = toCamel(api);
    expect(ui).toEqual({ accessToken: "x", items: [{ scheduledAt: "t", innerValue: { deepKey: 1 } }] });
    expect(toSnake(ui)).toEqual(api);
  });
  it("leaves primitives alone", () => {
    expect(toCamel("a_b")).toBe("a_b");
    expect(toSnake(null)).toBeNull();
  });
});
