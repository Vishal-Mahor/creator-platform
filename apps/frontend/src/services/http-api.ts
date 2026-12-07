import type { Api } from "./contract";
import { list, req } from "./http-client";

/** HTTP implementation of the Api contract. Endpoints match the backend in apps/backend. */
export const httpApi: Api = {
  getSettings: () => req("GET", "/settings"),
  updateSettings: (patch) => req("PUT", "/settings", patch),

  listIdeas: () => list("/trends"),
  discoverTrends: async (limit = 20) => {
    await req("POST", "/trends/discover", { sources: ["hacker_news"], limit });
  },
  setIdeaStatus: (id, status) => req("PUT", `/trends/${id}`, { status }),

  listScripts: () => list("/scripts"),
  getScript: (id) => req("GET", `/scripts/${id}`),
  generateScript: (input) => req("POST", "/scripts/generate", input),
  updateScript: (id, patch) => req("PUT", `/scripts/${id}`, patch),
  regenerateScript: (id) => req("POST", `/scripts/${id}/regenerate`),

  listVideos: () => list("/videos"),
  renderVideo: (input) => req("POST", "/videos/generate", input),

  listDrafts: () => list("/drafts"),
  updateDraft: (id, patch) => req("PUT", `/drafts/${id}`, patch),
  approveDraft: (id) => req("POST", `/drafts/${id}/approve`, { approved: true }),
  rejectDraft: (id, reason) => req("POST", `/drafts/${id}/reject`, { reason }),

  listAccounts: () => list("/social/accounts"),
  connectAccount: (platform) => req("POST", `/social/connect/${platform}`),
  disconnectAccount: (id) => req("DELETE", `/social/accounts/${id}`),

  listSchedules: () => list("/schedules"),
  createSchedule: (input) => req("POST", "/schedules", input),
  cancelSchedule: (id) => req("DELETE", `/schedules/${id}`),

  listPublishing: () => list("/publishing/history"),
  publishNow: (input) => req("POST", "/publishing/publish-now", input),
  retryPublishing: (id) => req("POST", `/publishing/${id}/retry`),
};
