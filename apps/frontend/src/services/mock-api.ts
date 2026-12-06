import { ApiError } from "@/lib/errors";
import type {
  AppSettings,
  Draft,
  IdeaStatus,
  Platform,
  PublishingJob,
  Schedule,
  Script,
  ScriptScene,
  SocialAccount,
  TrendIdea,
  Video,
} from "@/types";
import type { Api, GenerateScriptInput } from "./contract";

const RENDER_MS = 8_000;
const PUBLISH_MS = 7_000;
const HOUR = 3_600_000;

const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
const iso = (ms: number) => new Date(ms).toISOString();
const uid = (p: string) => `${p}-${Math.random().toString(36).slice(2, 8)}`;
const sumDuration = (body: ScriptScene[]) => body.reduce((a, s) => a + s.durationSeconds, 0);

function scenesFor(topic: string, total: number, variant = 0): ScriptScene[] {
  const split = [0.15, 0.35, 0.3, 0.2].map((r) => Math.max(3, Math.round(total * r)));
  const text = [
    [
      `Here is the core idea behind ${topic}.`,
      `Most explanations of ${topic} skip the part that matters.`,
    ],
    [
      `${topic} works by doing one small thing very well, then composing it.`,
      `Think of ${topic} as a pipeline: input, a clear rule, and a predictable output.`,
    ],
    [
      `Example: a request arrives, the rule is applied, and the result is reused next time.`,
      `Example: change one input and watch only the affected part recompute.`,
    ],
    [
      `Remember: keep it simple, measure it, and only then optimise.`,
      `The takeaway: understand the rule first, the tooling second.`,
    ],
  ];
  return split.map((d, i) => ({ text: text[i]![variant % 2]!, durationSeconds: d }));
}

export function createMockApi({ latency = 250 }: { latency?: number } = {}): Api {
  const t = Date.now();
  const reply = <T>(value: T): Promise<T> =>
    latency <= 0
      ? Promise.resolve(clone(value))
      : new Promise((resolve) => setTimeout(() => resolve(clone(value)), latency));

  // ---------- seed data
  let settings: AppSettings = {
    publishingPaused: true,
    cloudAiAllowed: false,
    defaultProvider: "ollama",
    providers: [
      { id: "ollama", name: "Ollama (local)", enabled: true, model: "qwen3.5:27b", local: true },
      { id: "openai", name: "OpenAI", enabled: false, model: "", local: false },
      { id: "anthropic", name: "Anthropic", enabled: false, model: "", local: false },
      { id: "gemini", name: "Gemini", enabled: false, model: "", local: false },
    ],
    dailyPublishCap: 2,
    missedPolicy: "publish_if_within_grace",
    graceWindowMinutes: 30,
  };

  const ideas: TrendIdea[] = [
    ["idea-1", "How Redis caching actually works", "Cache-aside, TTLs and eviction in 30 seconds.", "hacker_news", 0.92, 0.81, "new"],
    ["idea-2", "Why idempotency keys prevent double charges", "A practical look at retries and duplicate requests.", "rss", 0.88, 0.74, "new"],
    ["idea-3", "Postgres SKIP LOCKED as a job queue", "Build a safe worker queue without Redis.", "github", 0.85, 0.69, "saved"],
    ["idea-4", "What a Docker layer really is", "Layers, caching and why order matters in a Dockerfile.", "youtube", 0.8, 0.77, "new"],
    ["idea-5", "Rust ownership in one minute", "Moves, borrows and why the compiler says no.", "arxiv", 0.71, 0.6, "new"],
    ["idea-6", "Event loop vs threads", "Concurrency models explained with one analogy.", "rss", 0.66, 0.58, "dismissed"],
  ].map(([id, title, description, sourceType, relevanceScore, performanceScore, status], i) => ({
    id, title, description, sourceType, sourceUrl: "https://example.com/source",
    relevanceScore, performanceScore, status, createdAt: iso(t - (i + 1) * HOUR),
  })) as TrendIdea[];

  const mkScript = (id: string, title: string, status: Script["status"], total = 30): Script => {
    const body = scenesFor(title, total);
    return {
      id, title, hook: `Why does ${title.toLowerCase()} trip up so many developers?`, body,
      callToAction: "Follow for more engineering concepts.", language: "en",
      durationSeconds: sumDuration(body), provider: "mock", model: "mock-model", version: 1,
      status, createdAt: iso(t - 20 * HOUR),
    };
  };
  const scripts: Script[] = [
    mkScript("script-1", "Understanding Redis", "approved"),
    mkScript("script-2", "Idempotency keys", "generated"),
    mkScript("script-3", "Docker layers explained", "approved"),
    mkScript("script-4", "SQL indexes", "approved"),
  ];

  const mkVideo = (id: string, scriptId: string, title: string): Video => ({
    id, scriptId, title, template: "educational_vertical", resolution: "1080x1920",
    voice: "default", captionStyle: "animated", status: "ready", progress: 100,
    durationSeconds: 30, createdAt: iso(t - 18 * HOUR),
  });
  const videos: Video[] = [
    mkVideo("video-1", "script-1", "Understanding Redis"),
    mkVideo("video-2", "script-2", "Idempotency keys"),
    mkVideo("video-3", "script-3", "Docker layers explained"),
    mkVideo("video-4", "script-4", "SQL indexes"),
  ];

  const mkDraft = (id: string, videoId: string, title: string, status: Draft["status"]): Draft => ({
    id, videoId, title, caption: `${title} in 30 seconds. #coding #softwareengineering`,
    status, createdAt: iso(t - 17 * HOUR),
    ...(status === "approved" ? { approvedAt: iso(t - 10 * HOUR) } : {}),
    ...(status === "rejected" ? { rejectionReason: "Narration is too quiet in scene 2." } : {}),
  });
  const drafts: Draft[] = [
    mkDraft("draft-1", "video-1", "Understanding Redis", "approved"),
    mkDraft("draft-2", "video-2", "Idempotency keys", "pending_review"),
    mkDraft("draft-3", "video-3", "Docker layers explained", "approved"),
    mkDraft("draft-4", "video-4", "SQL indexes", "rejected"),
  ];

  let accounts: SocialAccount[] = [
    { id: "acc-ig", platform: "instagram", accountName: "@creator.dev", status: "active", tokenExpiresAt: iso(t + 40 * 24 * HOUR) },
    { id: "acc-yt", platform: "youtube", accountName: "Creator Dev", status: "expiring", tokenExpiresAt: iso(t + 5 * 24 * HOUR) },
  ];
  let schedules: Schedule[] = [
    { id: "sched-1", draftId: "draft-1", draftTitle: "Understanding Redis", socialAccountId: "acc-ig", platform: "instagram", scheduledAt: iso(t + 26 * HOUR), timezone: "Asia/Kolkata", status: "pending" },
  ];
  const publishing: PublishingJob[] = [
    { id: "pub-1", draftId: "draft-3", platform: "youtube", title: "Docker layers explained", status: "published", attempts: 1, externalPostId: "yt_8f2k1", publishedAt: iso(t - 6 * HOUR), updatedAt: iso(t - 6 * HOUR) },
    { id: "pub-2", draftId: "draft-3", platform: "instagram", title: "Docker layers explained", status: "failed", attempts: 3, errorMessage: "Instagram: media container expired before publish.", updatedAt: iso(t - 6 * HOUR) },
  ];
  const pubAccount = new Map<string, string>([["pub-1", "acc-yt"], ["pub-2", "acc-ig"]]);

  // Rendering and publishing progress are computed from start times, so no timers are needed.
  const renderStart = new Map<string, number>();
  const publishStart = new Map<string, number>();

  function tick(): void {
    const now = Date.now();
    for (const v of videos) {
      const started = renderStart.get(v.id);
      if (started === undefined || v.status === "ready") continue;
      const progress = Math.min(100, Math.round(((now - started) / RENDER_MS) * 100));
      v.progress = progress;
      v.status = progress >= 100 ? "ready" : progress > 0 ? "rendering" : "queued";
      if (v.status === "ready") {
        const script = scripts.find((s) => s.id === v.scriptId);
        v.durationSeconds = script?.durationSeconds ?? 30;
        if (!drafts.some((d) => d.videoId === v.id)) {
          drafts.unshift({
            id: uid("draft"), videoId: v.id, title: v.title,
            caption: `${v.title} #coding #tech`, status: "pending_review", createdAt: iso(now),
          });
        }
      }
    }
    for (const p of publishing) {
      const started = publishStart.get(p.id);
      if (started === undefined || p.status === "published" || p.status === "failed") continue;
      const ratio = (now - started) / PUBLISH_MS;
      p.status = ratio >= 1 ? "published" : ratio > 0.66 ? "publishing" : ratio > 0.33 ? "processing" : "uploading";
      p.updatedAt = iso(now);
      if (p.status === "published") {
        p.publishedAt = iso(now);
        p.externalPostId = uid("post");
      }
    }
  }

  const find = <T extends { id: string }>(list: T[], id: string, what: string): T => {
    const item = list.find((x) => x.id === id);
    if (!item) throw new ApiError(`${what} not found`, 404, "not_found");
    return item;
  };

  const impl: Api = {
    getSettings: () => reply(settings),
    updateSettings: (patch) => {
      settings = { ...settings, ...patch };
      return reply(settings);
    },

    listIdeas: () => reply(ideas),
    discoverTrends: () => {
      const pool: [string, string, TrendIdea["sourceType"]][] = [
        ["Server-sent events vs WebSockets", "When a simple stream beats a full duplex socket.", "rss"],
        ["What a vector database actually stores", "Embeddings, indexes and nearest neighbours.", "arxiv"],
        ["Git rebase without fear", "Rewrite history safely with three rules.", "github"],
      ];
      for (const [title, description, sourceType] of pool) {
        if (ideas.some((i) => i.title === title)) continue;
        ideas.unshift({
          id: uid("idea"), title, description, sourceType, sourceUrl: "https://example.com/new",
          relevanceScore: 0.6 + Math.random() * 0.35, performanceScore: 0.5 + Math.random() * 0.4,
          status: "new", createdAt: iso(Date.now()),
        });
      }
      return reply(undefined);
    },
    setIdeaStatus: (id, status: IdeaStatus) => {
      const idea = find(ideas, id, "Idea");
      idea.status = status;
      return reply(idea);
    },

    listScripts: () => reply([...scripts].sort((a, b) => b.createdAt.localeCompare(a.createdAt))),
    getScript: (id) => reply(find(scripts, id, "Script")),
    generateScript: (input: GenerateScriptInput) => {
      const body = scenesFor(input.topic, input.durationSeconds);
      const script: Script = {
        id: uid("script"), ideaId: input.ideaId, title: input.topic,
        hook: `Why does ${input.topic.toLowerCase()} matter more than you think?`, body,
        callToAction: "Follow for more engineering concepts.", language: input.language,
        durationSeconds: sumDuration(body), provider: "mock", model: "mock-model", version: 1,
        status: "generated", createdAt: iso(Date.now()),
      };
      scripts.unshift(script);
      if (input.ideaId) {
        const idea = ideas.find((i) => i.id === input.ideaId);
        if (idea) idea.status = "scripted";
      }
      return reply(script);
    },
    updateScript: (id, patch) => {
      const s = find(scripts, id, "Script");
      Object.assign(s, patch);
      s.durationSeconds = sumDuration(s.body);
      s.version += 1;
      s.status = "edited";
      return reply(s);
    },
    regenerateScript: (id) => {
      const s = find(scripts, id, "Script");
      s.body = scenesFor(s.title, s.durationSeconds || 30, s.version);
      s.durationSeconds = sumDuration(s.body);
      s.version += 1;
      s.status = "generated";
      return reply(s);
    },

    listVideos: () => {
      tick();
      return reply([...videos].sort((a, b) => b.createdAt.localeCompare(a.createdAt)));
    },
    renderVideo: (input) => {
      const script = find(scripts, input.scriptId, "Script");
      const video: Video = {
        id: uid("video"), scriptId: script.id, title: script.title, template: input.template,
        resolution: input.resolution, voice: input.voice, captionStyle: input.captionStyle,
        status: "queued", progress: 0, createdAt: iso(Date.now()),
      };
      videos.unshift(video);
      renderStart.set(video.id, Date.now());
      return reply(video);
    },

    listDrafts: () => {
      tick();
      return reply([...drafts].sort((a, b) => b.createdAt.localeCompare(a.createdAt)));
    },
    updateDraft: (id, patch) => {
      const d = find(drafts, id, "Draft");
      const changed =
        (patch.title !== undefined && patch.title !== d.title) ||
        (patch.caption !== undefined && patch.caption !== d.caption);
      Object.assign(d, patch);
      if (changed && d.status === "approved") {
        // Approval is bound to content: any edit sends the draft back to review.
        d.status = "pending_review";
        delete d.approvedAt;
      }
      return reply(d);
    },
    approveDraft: (id) => {
      const d = find(drafts, id, "Draft");
      d.status = "approved";
      d.approvedAt = iso(Date.now());
      delete d.rejectionReason;
      return reply(d);
    },
    rejectDraft: (id, reason) => {
      if (!reason.trim()) throw new ApiError("A rejection reason is required", 422, "validation");
      const d = find(drafts, id, "Draft");
      d.status = "rejected";
      d.rejectionReason = reason.trim();
      delete d.approvedAt;
      return reply(d);
    },

    listAccounts: () => reply(accounts),
    connectAccount: (platform: Platform) => {
      if (accounts.some((a) => a.platform === platform)) {
        throw new ApiError(`A ${platform} account is already connected`, 409, "conflict");
      }
      const account: SocialAccount = {
        id: uid("acc"), platform,
        accountName: platform === "instagram" ? "@new.account" : "New Channel",
        status: "active", tokenExpiresAt: iso(Date.now() + 60 * 24 * HOUR),
      };
      accounts.push(account);
      return reply({ account });
    },
    disconnectAccount: (id) => {
      find(accounts, id, "Account");
      accounts = accounts.filter((a) => a.id !== id);
      schedules = schedules.map((s) => (s.socialAccountId === id && s.status === "pending" ? { ...s, status: "cancelled" } : s));
      return reply(undefined);
    },

    listSchedules: () => reply([...schedules].sort((a, b) => a.scheduledAt.localeCompare(b.scheduledAt))),
    createSchedule: (input) => {
      const draft = find(drafts, input.draftId, "Draft");
      const account = find(accounts, input.socialAccountId, "Account");
      if (draft.status !== "approved") throw new ApiError("Only approved drafts can be scheduled", 409, "not_approved");
      if (account.status === "needs_reauth" || account.status === "disabled") {
        throw new ApiError("This account needs to be reconnected first", 409, "account_unavailable");
      }
      if (new Date(input.scheduledAt).getTime() <= Date.now()) {
        throw new ApiError("Scheduled time must be in the future", 422, "validation");
      }
      const schedule: Schedule = {
        id: uid("sched"), draftId: draft.id, draftTitle: draft.title, socialAccountId: account.id,
        platform: account.platform, scheduledAt: input.scheduledAt, timezone: input.timezone, status: "pending",
      };
      schedules.push(schedule);
      return reply(schedule);
    },
    cancelSchedule: (id) => {
      const s = find(schedules, id, "Schedule");
      s.status = "cancelled";
      return reply(undefined);
    },

    listPublishing: () => {
      tick();
      return reply([...publishing].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt)));
    },
    publishNow: (input) => {
      if (settings.publishingPaused) throw new ApiError("Publishing is paused", 423, "publishing_paused");
      const draft = find(drafts, input.draftId, "Draft");
      const account = find(accounts, input.socialAccountId, "Account");
      if (draft.status !== "approved") throw new ApiError("Draft is not approved", 409, "not_approved");
      if (account.status === "needs_reauth" || account.status === "disabled") {
        throw new ApiError("This account needs to be reconnected first", 409, "account_unavailable");
      }
      tick();
      const duplicate = publishing.some(
        (p) => p.draftId === draft.id && pubAccount.get(p.id) === account.id && p.status !== "failed",
      );
      if (duplicate) throw new ApiError("This draft is already published or in progress for that account", 409, "duplicate");
      const job: PublishingJob = {
        id: uid("pub"), draftId: draft.id, platform: account.platform, title: draft.title,
        status: "queued", attempts: 1, updatedAt: iso(Date.now()),
      };
      publishing.unshift(job);
      pubAccount.set(job.id, account.id);
      publishStart.set(job.id, Date.now());
      return reply(job);
    },
    retryPublishing: (id) => {
      const job = find(publishing, id, "Publishing job");
      if (job.status !== "failed" && job.status !== "unknown") {
        throw new ApiError("Only failed or unknown jobs can be retried", 409, "invalid_state");
      }
      if (settings.publishingPaused) throw new ApiError("Publishing is paused", 423, "publishing_paused");
      job.status = "queued";
      job.attempts += 1;
      delete job.errorMessage;
      job.updatedAt = iso(Date.now());
      publishStart.set(job.id, Date.now());
      return reply(job);
    },
  };

  // Errors thrown by the rules above must surface as rejected promises, like a real HTTP client.
  const wrapped = Object.fromEntries(
    Object.entries(impl).map(([name, fn]) => [
      name,
      (...args: unknown[]) => {
        try {
          return (fn as (...a: unknown[]) => Promise<unknown>)(...args);
        } catch (error) {
          return Promise.reject(error);
        }
      },
    ]),
  );
  return wrapped as unknown as Api;
}

export const mockApi: Api = createMockApi();
