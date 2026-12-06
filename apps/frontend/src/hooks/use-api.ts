"use client";

import { useMutation, useQuery, useQueryClient, type QueryKey } from "@tanstack/react-query";
import { api } from "@/services/api";
import type {
  CreateScheduleInput,
  GenerateScriptInput,
  PublishNowInput,
  RenderVideoInput,
  UpdateScriptInput,
} from "@/services/contract";
import type { AppSettings, IdeaStatus, Platform } from "@/types";

export const qk = {
  settings: ["settings"],
  ideas: ["ideas"],
  scripts: ["scripts"],
  script: (id: string) => ["scripts", id],
  videos: ["videos"],
  drafts: ["drafts"],
  accounts: ["accounts"],
  schedules: ["schedules"],
  publishing: ["publishing"],
} as const;

const POLL_MS = 1500;

export const useSettings = () => useQuery({ queryKey: qk.settings, queryFn: () => api.getSettings() });
export const useIdeas = () => useQuery({ queryKey: qk.ideas, queryFn: () => api.listIdeas() });
export const useScripts = () => useQuery({ queryKey: qk.scripts, queryFn: () => api.listScripts() });
export const useScript = (id: string) =>
  useQuery({ queryKey: qk.script(id), queryFn: () => api.getScript(id) });
// Drafts appear when a render finishes, so poll gently.
export const useDrafts = () =>
  useQuery({ queryKey: qk.drafts, queryFn: () => api.listDrafts(), refetchInterval: 5000 });
export const useAccounts = () => useQuery({ queryKey: qk.accounts, queryFn: () => api.listAccounts() });
export const useSchedules = () => useQuery({ queryKey: qk.schedules, queryFn: () => api.listSchedules() });

export const useVideos = () =>
  useQuery({
    queryKey: qk.videos,
    queryFn: () => api.listVideos(),
    refetchInterval: (q) =>
      q.state.data?.some((v) => v.status === "queued" || v.status === "rendering") ? POLL_MS : false,
  });

export const usePublishing = () =>
  useQuery({
    queryKey: qk.publishing,
    queryFn: () => api.listPublishing(),
    refetchInterval: (q) =>
      q.state.data?.some((p) => ["queued", "uploading", "processing", "publishing"].includes(p.status))
        ? POLL_MS
        : false,
  });

function useAction<TIn, TOut>(fn: (input: TIn) => Promise<TOut>, invalidate: QueryKey[]) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => Promise.all(invalidate.map((queryKey) => qc.invalidateQueries({ queryKey }))),
  });
}

export const useUpdateSettings = () =>
  useAction((patch: Partial<AppSettings>) => api.updateSettings(patch), [qk.settings]);

export const useDiscover = () => useAction(() => api.discoverTrends(), [qk.ideas]);
export const useSetIdeaStatus = () =>
  useAction(({ id, status }: { id: string; status: IdeaStatus }) => api.setIdeaStatus(id, status), [qk.ideas]);

export const useGenerateScript = () =>
  useAction((input: GenerateScriptInput) => api.generateScript(input), [qk.scripts, qk.ideas]);
export const useUpdateScript = () =>
  useAction(({ id, patch }: { id: string; patch: UpdateScriptInput }) => api.updateScript(id, patch), [qk.scripts]);
export const useRegenerateScript = () =>
  useAction((id: string) => api.regenerateScript(id), [qk.scripts]);

export const useRenderVideo = () => useAction((input: RenderVideoInput) => api.renderVideo(input), [qk.videos]);

export const useUpdateDraft = () =>
  useAction(
    ({ id, patch }: { id: string; patch: { title?: string; caption?: string } }) => api.updateDraft(id, patch),
    [qk.drafts],
  );
export const useApproveDraft = () => useAction((id: string) => api.approveDraft(id), [qk.drafts]);
export const useRejectDraft = () =>
  useAction(({ id, reason }: { id: string; reason: string }) => api.rejectDraft(id, reason), [qk.drafts]);

export const useConnectAccount = () => useAction((p: Platform) => api.connectAccount(p), [qk.accounts]);
export const useDisconnectAccount = () =>
  useAction((id: string) => api.disconnectAccount(id), [qk.accounts, qk.schedules]);

export const useCreateSchedule = () =>
  useAction((input: CreateScheduleInput) => api.createSchedule(input), [qk.schedules]);
export const useCancelSchedule = () => useAction((id: string) => api.cancelSchedule(id), [qk.schedules]);

export const usePublishNow = () =>
  useAction((input: PublishNowInput) => api.publishNow(input), [qk.publishing]);
export const useRetryPublishing = () => useAction((id: string) => api.retryPublishing(id), [qk.publishing]);
