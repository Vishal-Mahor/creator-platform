export type ID = string;
export type Platform = "instagram" | "youtube";

export type IdeaStatus = "new" | "saved" | "dismissed" | "scripted";
export type IdeaSource = "hacker_news" | "github" | "arxiv" | "rss" | "youtube" | "manual";

export interface TrendIdea {
  id: ID;
  title: string;
  description: string;
  sourceType: IdeaSource;
  sourceUrl: string;
  relevanceScore: number; // 0..1
  performanceScore: number; // 0..1
  status: IdeaStatus;
  createdAt: string;
}

export interface ScriptScene {
  text: string;
  durationSeconds: number;
}
export type ScriptStatus = "generated" | "edited" | "approved";

export interface Script {
  id: ID;
  ideaId?: ID;
  title: string;
  hook: string;
  body: ScriptScene[];
  callToAction: string;
  language: string;
  durationSeconds: number;
  provider: string;
  model: string;
  version: number;
  status: ScriptStatus;
  createdAt: string;
}

export type VideoStatus = "queued" | "rendering" | "ready" | "failed";
export interface Video {
  id: ID;
  scriptId: ID;
  title: string;
  template: string;
  resolution: string;
  voice: string;
  captionStyle: string;
  status: VideoStatus;
  progress: number; // 0..100
  durationSeconds?: number;
  /** True once a real video file exists. Placeholder renders have none. */
  hasMedia?: boolean;
  createdAt: string;
}

export type DraftStatus = "pending_review" | "approved" | "rejected";
export interface Draft {
  id: ID;
  videoId: ID;
  title: string;
  caption: string;
  status: DraftStatus;
  rejectionReason?: string;
  approvedAt?: string;
  createdAt: string;
}

export type AccountStatus = "active" | "expiring" | "needs_reauth" | "disabled";
export interface SocialAccount {
  id: ID;
  platform: Platform;
  accountName: string;
  status: AccountStatus;
  tokenExpiresAt?: string;
}

export type ScheduleStatus = "pending" | "published" | "cancelled" | "failed";
export interface Schedule {
  id: ID;
  draftId: ID;
  draftTitle: string;
  socialAccountId: ID;
  platform: Platform;
  scheduledAt: string;
  timezone: string;
  status: ScheduleStatus;
}

export type PublishStatus =
  | "queued"
  | "uploading"
  | "processing"
  | "publishing"
  | "published"
  | "failed"
  | "unknown"
  | "blocked";
export interface PublishingJob {
  id: ID;
  draftId: ID;
  scheduleId?: ID;
  platform: Platform;
  title: string;
  status: PublishStatus;
  attempts: number;
  externalPostId?: string;
  errorMessage?: string;
  /** True when nothing was really posted (no platform adapter yet). */
  dryRun?: boolean;
  publishedAt?: string;
  updatedAt: string;
}

export interface ProviderConfig {
  id: string;
  name: string;
  enabled: boolean;
  model: string;
  local: boolean;
}
export type MissedPolicy = "publish_if_within_grace" | "require_confirmation" | "skip";
export interface AppSettings {
  publishingPaused: boolean;
  cloudAiAllowed: boolean;
  defaultProvider: string;
  providers: ProviderConfig[];
  dailyPublishCap: number;
  missedPolicy: MissedPolicy;
  graceWindowMinutes: number;
}
