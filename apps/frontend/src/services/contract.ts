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

export interface GenerateScriptInput {
  topic: string;
  ideaId?: string;
  durationSeconds: number;
  style: string;
  language: string;
}
export interface UpdateScriptInput {
  title?: string;
  hook?: string;
  body?: ScriptScene[];
  callToAction?: string;
}
export interface RenderVideoInput {
  scriptId: string;
  template: string;
  resolution: string;
  voice: string;
  captionStyle: string;
}
export interface CreateScheduleInput {
  draftId: string;
  socialAccountId: string;
  scheduledAt: string; // ISO, UTC
  timezone: string; // IANA
}
export interface PublishNowInput {
  draftId: string;
  socialAccountId: string;
}
export interface ConnectResult {
  account?: SocialAccount;
  redirectUrl?: string;
}

/** Everything the UI needs from a backend. Implemented by the mock and the HTTP client. */
export interface Api {
  getSettings(): Promise<AppSettings>;
  updateSettings(patch: Partial<AppSettings>): Promise<AppSettings>;

  listIdeas(): Promise<TrendIdea[]>;
  discoverTrends(limit?: number): Promise<void>;
  setIdeaStatus(id: string, status: IdeaStatus): Promise<TrendIdea>;

  listScripts(): Promise<Script[]>;
  getScript(id: string): Promise<Script>;
  generateScript(input: GenerateScriptInput): Promise<Script>;
  updateScript(id: string, patch: UpdateScriptInput): Promise<Script>;
  regenerateScript(id: string): Promise<Script>;

  listVideos(): Promise<Video[]>;
  renderVideo(input: RenderVideoInput): Promise<Video>;

  listDrafts(): Promise<Draft[]>;
  updateDraft(id: string, patch: { title?: string; caption?: string }): Promise<Draft>;
  approveDraft(id: string): Promise<Draft>;
  rejectDraft(id: string, reason: string): Promise<Draft>;

  listAccounts(): Promise<SocialAccount[]>;
  connectAccount(platform: Platform): Promise<ConnectResult>;
  disconnectAccount(id: string): Promise<void>;

  listSchedules(): Promise<Schedule[]>;
  createSchedule(input: CreateScheduleInput): Promise<Schedule>;
  cancelSchedule(id: string): Promise<void>;

  listPublishing(): Promise<PublishingJob[]>;
  publishNow(input: PublishNowInput): Promise<PublishingJob>;
  retryPublishing(id: string): Promise<PublishingJob>;
}
