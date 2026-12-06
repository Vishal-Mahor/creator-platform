import { Badge, type BadgeVariant } from "@/components/ui/badge";

const MAP: Record<string, { label: string; variant: BadgeVariant }> = {
  // ideas
  new: { label: "New", variant: "default" },
  saved: { label: "Saved", variant: "success" },
  dismissed: { label: "Dismissed", variant: "neutral" },
  scripted: { label: "Scripted", variant: "outline" },
  // scripts
  generated: { label: "Generated", variant: "neutral" },
  edited: { label: "Edited", variant: "warning" },
  // drafts + scripts
  approved: { label: "Approved", variant: "success" },
  pending_review: { label: "Pending review", variant: "warning" },
  rejected: { label: "Rejected", variant: "destructive" },
  // videos
  queued: { label: "Queued", variant: "neutral" },
  rendering: { label: "Rendering", variant: "default" },
  ready: { label: "Ready", variant: "success" },
  failed: { label: "Failed", variant: "destructive" },
  // accounts
  active: { label: "Active", variant: "success" },
  expiring: { label: "Expiring soon", variant: "warning" },
  needs_reauth: { label: "Needs reconnect", variant: "destructive" },
  disabled: { label: "Disabled", variant: "neutral" },
  // schedules + publishing
  pending: { label: "Scheduled", variant: "default" },
  published: { label: "Published", variant: "success" },
  cancelled: { label: "Cancelled", variant: "neutral" },
  uploading: { label: "Uploading", variant: "default" },
  processing: { label: "Processing", variant: "default" },
  publishing: { label: "Publishing", variant: "default" },
  unknown: { label: "Needs check", variant: "warning" },
  blocked: { label: "Blocked", variant: "destructive" },
};

export function StatusBadge({ status }: { status: string }) {
  const entry = MAP[status] ?? { label: status, variant: "neutral" as const };
  return <Badge variant={entry.variant}>{entry.label}</Badge>;
}
