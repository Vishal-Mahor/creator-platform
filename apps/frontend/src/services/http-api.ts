import { API_BASE_URL } from "@/lib/config";
import { toCamel, toSnake } from "@/lib/case";
import { ApiError } from "@/lib/errors";
import type { Api } from "./contract";

interface Problem {
  title?: string;
  detail?: string;
  code?: string;
}

async function req<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    method,
    credentials: "include",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(toSnake(body)),
  });
  if (!res.ok) {
    let problem: Problem = {};
    try {
      problem = toCamel<Problem>(await res.json());
    } catch {
      /* body was not JSON */
    }
    throw new ApiError(problem.detail ?? problem.title ?? res.statusText, res.status, problem.code);
  }
  if (res.status === 204) return undefined as T;
  return toCamel<T>(await res.json());
}

/** List endpoints may return a bare array or { items: [...] }. */
async function list<T>(path: string): Promise<T[]> {
  const data = await req<T[] | { items: T[] }>("GET", path);
  return Array.isArray(data) ? data : data.items;
}

/**
 * HTTP implementation of the Api contract, following the blueprint endpoints.
 * Endpoints marked TODO(contract) are not in the blueprint yet and must be added to the backend.
 */
export const httpApi: Api = {
  getSettings: () => req("GET", "/settings"), // TODO(contract)
  updateSettings: (patch) => req("PUT", "/settings", patch), // TODO(contract)

  listIdeas: () => list("/trends"),
  discoverTrends: async (limit = 20) => {
    await req("POST", "/trends/discover", { sources: ["hacker_news", "github", "rss"], limit });
  },
  setIdeaStatus: (id, status) => req("PUT", `/trends/${id}`, { status }), // TODO(contract)

  listScripts: () => list("/scripts"),
  getScript: (id) => req("GET", `/scripts/${id}`),
  generateScript: (input) =>
    req("POST", "/scripts/generate", {
      topic: input.topic,
      ideaId: input.ideaId,
      durationSeconds: input.durationSeconds,
      language: input.language,
      style: input.style,
    }),
  updateScript: (id, patch) => req("PUT", `/scripts/${id}`, patch),
  regenerateScript: (id) => req("POST", `/scripts/${id}/regenerate`),

  listVideos: () => list("/videos"),
  renderVideo: (input) => req("POST", "/videos/generate", input),

  listDrafts: () => list("/drafts"),
  updateDraft: (id, patch) => req("PUT", `/drafts/${id}`, patch),
  approveDraft: (id) => req("POST", `/drafts/${id}/approve`, { approved: true }),
  rejectDraft: (id, reason) => req("POST", `/drafts/${id}/reject`, { reason }),

  listAccounts: () => list("/social/accounts"),
  connectAccount: (platform) => req("POST", `/social/connect/${platform}`), // returns { redirectUrl }
  disconnectAccount: (id) => req("DELETE", `/social/accounts/${id}`),

  listSchedules: () => list("/schedules"),
  createSchedule: (input) => req("POST", "/schedules", input),
  cancelSchedule: (id) => req("DELETE", `/schedules/${id}`),

  listPublishing: () => list("/publishing/history"),
  publishNow: (input) => req("POST", "/publishing/publish-now", input), // TODO(contract)
  retryPublishing: (id) => req("POST", `/publishing/${id}/retry`),
};
