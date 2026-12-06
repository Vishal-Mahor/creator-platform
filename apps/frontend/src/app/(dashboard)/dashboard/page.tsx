"use client";

import Link from "next/link";
import { AlertTriangle, CalendarClock, CheckCircle2, FileClock, Film } from "lucide-react";
import { PageHeader } from "@/components/common/page-header";
import { PlatformLabel } from "@/components/common/platform-badge";
import { StatusBadge } from "@/components/common/status-badge";
import { EmptyState } from "@/components/common/empty-state";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAccounts, useDrafts, usePublishing, useSchedules, useVideos } from "@/hooks/use-api";
import { formatDateTime, relativeTime } from "@/lib/utils";

function Stat({ label, value, icon: Icon, href, loading }: { label: string; value: number; icon: typeof Film; href: string; loading: boolean }) {
  return (
    <Link href={href}>
      <Card className="transition-colors hover:border-primary/50">
        <CardContent className="flex items-center justify-between pt-5">
          <div>
            <p className="text-sm text-muted-foreground">{label}</p>
            {loading ? <Skeleton className="mt-2 h-8 w-12" /> : <p className="mt-1 text-3xl font-semibold">{value}</p>}
          </div>
          <Icon className="h-8 w-8 text-primary/70" aria-hidden />
        </CardContent>
      </Card>
    </Link>
  );
}

export default function DashboardPage() {
  const videos = useVideos();
  const drafts = useDrafts();
  const schedules = useSchedules();
  const publishing = usePublishing();
  const accounts = useAccounts();

  const pending = (drafts.data ?? []).filter((d) => d.status === "pending_review");
  const upcoming = (schedules.data ?? []).filter((s) => s.status === "pending").slice(0, 5);
  const published = (publishing.data ?? []).filter((p) => p.status === "published").length;
  const attention = (accounts.data ?? []).filter((a) => a.status !== "active");
  const failed = (publishing.data ?? []).filter((p) => p.status === "failed" || p.status === "unknown");

  const activity = [
    ...(drafts.data ?? []).map((d) => ({ id: `d-${d.id}`, text: `Draft created: ${d.title}`, at: d.createdAt })),
    ...(publishing.data ?? []).map((p) => ({ id: `p-${p.id}`, text: `${p.title}: ${p.status} on ${p.platform}`, at: p.updatedAt })),
  ]
    .sort((a, b) => b.at.localeCompare(a.at))
    .slice(0, 6);

  return (
    <>
      <PageHeader title="Overview" description="What is ready, what needs a decision and what is going out next." />

      {(attention.length > 0 || failed.length > 0) && (
        <Card className="mb-6 border-warning/40">
          <CardContent className="flex items-start gap-3 pt-5">
            <AlertTriangle className="mt-0.5 h-5 w-5 text-warning" aria-hidden />
            <div className="text-sm">
              {attention.map((a) => (
                <p key={a.id}>
                  {a.accountName} ({a.platform}) is {a.status.replace("_", " ")}. <Link className="text-primary underline" href="/settings">Manage accounts</Link>
                </p>
              ))}
              {failed.length > 0 && (
                <p>
                  {failed.length} publishing job(s) need attention. <Link className="text-primary underline" href="/publishing">Review</Link>
                </p>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Total videos" value={videos.data?.length ?? 0} icon={Film} href="/studio" loading={videos.isLoading} />
        <Stat label="Pending drafts" value={pending.length} icon={FileClock} href="/drafts" loading={drafts.isLoading} />
        <Stat label="Upcoming posts" value={upcoming.length} icon={CalendarClock} href="/calendar" loading={schedules.isLoading} />
        <Stat label="Published" value={published} icon={CheckCircle2} href="/publishing" loading={publishing.isLoading} />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Awaiting review</CardTitle>
            <CardDescription>Drafts that need your approval</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {pending.length === 0 ? (
              <EmptyState title="Nothing to review" />
            ) : (
              pending.slice(0, 5).map((d) => (
                <Link key={d.id} href="/drafts" className="flex items-center justify-between rounded-md border border-border p-3 hover:bg-muted">
                  <span className="truncate text-sm font-medium">{d.title}</span>
                  <StatusBadge status={d.status} />
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Upcoming posts</CardTitle>
            <CardDescription>Next scheduled publications</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {upcoming.length === 0 ? (
              <EmptyState title="Nothing scheduled" />
            ) : (
              upcoming.map((s) => (
                <div key={s.id} className="rounded-md border border-border p-3">
                  <p className="truncate text-sm font-medium">{s.draftTitle}</p>
                  <div className="mt-1 flex items-center justify-between text-xs text-muted-foreground">
                    <PlatformLabel platform={s.platform} />
                    <span>{formatDateTime(s.scheduledAt, s.timezone)}</span>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent activity</CardTitle>
          </CardHeader>
          <CardContent>
            {activity.length === 0 ? (
              <EmptyState title="No activity yet" />
            ) : (
              <ul className="space-y-3">
                {activity.map((a) => (
                  <li key={a.id} className="text-sm">
                    <p>{a.text}</p>
                    <p className="text-xs text-muted-foreground">{relativeTime(a.at)}</p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
