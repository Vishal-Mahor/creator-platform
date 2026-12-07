import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { req } from "./http-client";

const json = (status: number, body: unknown = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("http client", () => {
  beforeEach(() => {
    document.cookie = "cp_csrf=tok123; path=/";
  });
  afterEach(() => vi.restoreAllMocks());

  it("sends the CSRF header on changes but not on reads, and converts key case", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async () => json(200, { created_at: "t" }));
    const out = await req<{ createdAt: string }>("POST", "/things", { someValue: 1 });
    expect(out.createdAt).toBe("t");
    const [, init] = fetchMock.mock.calls[0]!;
    expect((init!.headers as Record<string, string>)["X-CSRF-Token"]).toBe("tok123");
    expect(init!.body).toBe('{"some_value":1}');
    await req("GET", "/things");
    expect((fetchMock.mock.calls[1]![1]!.headers as Record<string, string>)["X-CSRF-Token"]).toBeUndefined();
  });

  it("turns problem+json into an ApiError with the server message and code", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => json(409, { detail: "Already published", code: "duplicate" }));
    await expect(req("POST", "/x")).rejects.toMatchObject({ message: "Already published", status: 409, code: "duplicate" });
  });

  it("refreshes an expired session once and retries the request", async () => {
    const calls: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      calls.push(String(url));
      if (String(url).endsWith("/auth/refresh")) return json(200);
      return json(calls.filter((c) => c.endsWith("/data")).length === 1 ? 401 : 200, { ok: true });
    });
    await expect(req("GET", "/data")).resolves.toEqual({ ok: true });
    expect(calls.map((c) => c.replace("/api/v1", ""))).toEqual(["/data", "/auth/refresh", "/data"]);
  });
});
