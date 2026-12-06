import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/errors";
import { createMockApi } from "./mock-api";

const fresh = () => createMockApi({ latency: 0 });

describe("mock api business rules", () => {
  beforeEach(() => vi.useFakeTimers({ toFake: ["Date"] }));
  afterEach(() => vi.useRealTimers());

  it("starts with publishing paused and cloud AI off", async () => {
    const s = await fresh().getSettings();
    expect(s.publishingPaused).toBe(true);
    expect(s.cloudAiAllowed).toBe(false);
  });

  it("sends an approved draft back to review when its caption changes", async () => {
    const api = fresh();
    const before = (await api.listDrafts()).find((d) => d.id === "draft-1")!;
    expect(before.status).toBe("approved");
    const after = await api.updateDraft("draft-1", { caption: "A new caption" });
    expect(after.status).toBe("pending_review");
    expect(after.approvedAt).toBeUndefined();
  });

  it("requires a reason to reject", async () => {
    await expect(fresh().rejectDraft("draft-2", "  ")).rejects.toBeInstanceOf(ApiError);
  });

  it("blocks publishing while paused", async () => {
    await expect(fresh().publishNow({ draftId: "draft-1", socialAccountId: "acc-ig" })).rejects.toMatchObject({ code: "publishing_paused" });
  });

  it("does not publish the same draft twice to one account", async () => {
    const api = fresh();
    await api.updateSettings({ publishingPaused: false });
    await api.publishNow({ draftId: "draft-1", socialAccountId: "acc-ig" });
    await expect(api.publishNow({ draftId: "draft-1", socialAccountId: "acc-ig" })).rejects.toMatchObject({ code: "duplicate" });
  });

  it("only schedules approved drafts, in the future", async () => {
    const api = fresh();
    const future = new Date(Date.now() + 3_600_000).toISOString();
    await expect(api.createSchedule({ draftId: "draft-2", socialAccountId: "acc-ig", scheduledAt: future, timezone: "UTC" })).rejects.toMatchObject({ code: "not_approved" });
    await expect(api.createSchedule({ draftId: "draft-1", socialAccountId: "acc-ig", scheduledAt: new Date(Date.now() - 1000).toISOString(), timezone: "UTC" })).rejects.toMatchObject({ code: "validation" });
    const ok = await api.createSchedule({ draftId: "draft-1", socialAccountId: "acc-ig", scheduledAt: future, timezone: "UTC" });
    expect(ok.status).toBe("pending");
  });

  it("finishes a render and creates a pending draft", async () => {
    const api = fresh();
    const video = await api.renderVideo({ scriptId: "script-1", template: "educational_vertical", resolution: "1080x1920", voice: "default", captionStyle: "animated" });
    expect(video.status).toBe("queued");
    vi.setSystemTime(Date.now() + 9_000);
    const done = (await api.listVideos()).find((v) => v.id === video.id)!;
    expect(done.status).toBe("ready");
    const draft = (await api.listDrafts()).find((d) => d.videoId === video.id);
    expect(draft?.status).toBe("pending_review");
  });

  it("marks an idea as scripted after generating from it", async () => {
    const api = fresh();
    await api.generateScript({ topic: "Test topic", ideaId: "idea-1", durationSeconds: 30, style: "educational", language: "en" });
    expect((await api.listIdeas()).find((i) => i.id === "idea-1")?.status).toBe("scripted");
  });
});
