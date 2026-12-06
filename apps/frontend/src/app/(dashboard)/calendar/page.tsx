"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { EmptyState, ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { PlatformLabel } from "@/components/common/platform-badge";
import { StatusBadge } from "@/components/common/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { useAccounts, useCancelSchedule, useCreateSchedule, useDrafts, useSchedules } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import { cn, formatDateTime } from "@/lib/utils";

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const dayKey = (d: Date) => d.toLocaleDateString("en-CA"); // YYYY-MM-DD in local time

function localInputValue(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function CalendarInner() {
  const params = useSearchParams();
  const schedules = useSchedules();
  const drafts = useDrafts();
  const accounts = useAccounts();
  const create = useCreateSchedule();
  const cancel = useCancelSchedule();

  // Initialised in an effect so server and client markup match (no clock during render).
  const [month, setMonth] = useState<Date | null>(null);
  const [draftId, setDraftId] = useState(params.get("draft") ?? "");
  const [accountId, setAccountId] = useState("");
  const [when, setWhen] = useState("");
  const [timezone, setTimezone] = useState("UTC");

  useEffect(() => {
    const now = new Date();
    setMonth(new Date(now.getFullYear(), now.getMonth(), 1));
    setWhen(localInputValue(new Date(now.getTime() + 24 * 3_600_000)));
    setTimezone(Intl.DateTimeFormat().resolvedOptions().timeZone);
  }, []);

  const approved = (drafts.data ?? []).filter((d) => d.status === "approved");
  const usable = (accounts.data ?? []).filter((a) => a.status === "active" || a.status === "expiring");
  const active = (schedules.data ?? []).filter((s) => s.status === "pending");

  const byDay = useMemo(() => {
    const map = new Map<string, typeof active>();
    for (const s of active) {
      const k = dayKey(new Date(s.scheduledAt));
      map.set(k, [...(map.get(k) ?? []), s]);
    }
    return map;
  }, [active]);

  const cells = useMemo(() => {
    if (!month) return [];
    const first = new Date(month.getFullYear(), month.getMonth(), 1);
    const start = new Date(first);
    start.setDate(1 - first.getDay());
    return Array.from({ length: 42 }, (_, i) => {
      const d = new Date(start);
      d.setDate(start.getDate() + i);
      return d;
    });
  }, [month]);

  const effectiveDraft = draftId || approved[0]?.id || "";
  const effectiveAccount = accountId || usable[0]?.id || "";

  function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    create.mutate({
      draftId: effectiveDraft,
      socialAccountId: effectiveAccount,
      scheduledAt: new Date(when).toISOString(),
      timezone,
    });
  }

  return (
    <>
      <PageHeader title="Calendar" description="Only approved drafts can be scheduled. Times are stored in UTC and shown in the zone you choose." />
      <div className="grid gap-6 xl:grid-cols-[1fr_340px]">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle>{month ? month.toLocaleDateString(undefined, { month: "long", year: "numeric" }) : " "}</CardTitle>
            <div className="flex gap-1">
              <Button variant="ghost" size="icon" aria-label="Previous month" disabled={!month} onClick={() => month && setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}>
                <ChevronLeft className="h-4 w-4" aria-hidden />
              </Button>
              <Button variant="ghost" size="icon" aria-label="Next month" disabled={!month} onClick={() => month && setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))}>
                <ChevronRight className="h-4 w-4" aria-hidden />
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-7 gap-px overflow-hidden rounded-md border border-border bg-border text-xs">
              {DAYS.map((d) => <div key={d} className="bg-muted p-2 text-center font-medium text-muted-foreground">{d}</div>)}
              {cells.map((d) => {
                const items = byDay.get(dayKey(d)) ?? [];
                const inMonth = month ? d.getMonth() === month.getMonth() : false;
                const isToday = dayKey(d) === dayKey(new Date());
                return (
                  <div key={d.toISOString()} className={cn("min-h-[84px] bg-card p-1.5", !inMonth && "opacity-40")}>
                    <span className={cn("inline-flex h-5 w-5 items-center justify-center rounded-full", isToday && "bg-primary text-primary-foreground")}>
                      {d.getDate()}
                    </span>
                    {items.map((s) => (
                      <div key={s.id} title={s.draftTitle} className={cn("mt-1 truncate rounded px-1 py-0.5", s.platform === "instagram" ? "bg-pink-500/20 text-pink-300" : "bg-red-500/20 text-red-300")}>
                        {s.draftTitle}
                      </div>
                    ))}
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Schedule a post</CardTitle>
              <CardDescription>Choose an approved draft and a connected account.</CardDescription>
            </CardHeader>
            <CardContent>
              {approved.length === 0 ? (
                <EmptyState title="No approved drafts" description="Approve a draft first." />
              ) : (
                <form onSubmit={onSubmit} className="space-y-4">
                  <div>
                    <Label htmlFor="draft">Draft</Label>
                    <Select id="draft" value={effectiveDraft} onChange={(e) => setDraftId(e.target.value)}>
                      {approved.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
                    </Select>
                  </div>
                  <div>
                    <Label htmlFor="account">Account</Label>
                    <Select id="account" value={effectiveAccount} onChange={(e) => setAccountId(e.target.value)}>
                      {usable.map((a) => <option key={a.id} value={a.id}>{a.accountName} ({a.platform})</option>)}
                    </Select>
                  </div>
                  <div>
                    <Label htmlFor="when">Date and time</Label>
                    <Input id="when" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
                  </div>
                  <div>
                    <Label htmlFor="tz">Time zone</Label>
                    <Select id="tz" value={timezone} onChange={(e) => setTimezone(e.target.value)}>
                      {Array.from(new Set([timezone, "Asia/Kolkata", "UTC", "America/New_York", "Europe/London"])).map((z) => <option key={z}>{z}</option>)}
                    </Select>
                  </div>
                  <ErrorNote message={create.error ? errorMessage(create.error) : null} />
                  <Button type="submit" className="w-full" disabled={create.isPending || !effectiveDraft || !effectiveAccount}>
                    {create.isPending ? "Scheduling..." : "Schedule"}
                  </Button>
                </form>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>Upcoming</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {active.length === 0 && <p className="text-sm text-muted-foreground">Nothing scheduled.</p>}
              {active.map((s) => (
                <div key={s.id} className="rounded-md border border-border p-3 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate font-medium">{s.draftTitle}</p>
                    <StatusBadge status={s.status} />
                  </div>
                  <div className="mt-1 flex items-center justify-between text-xs text-muted-foreground">
                    <PlatformLabel platform={s.platform} />
                    <span>{formatDateTime(s.scheduledAt, s.timezone)}</span>
                  </div>
                  <Button variant="ghost" size="sm" className="mt-2 px-0 text-destructive" disabled={cancel.isPending} onClick={() => cancel.mutate(s.id)}>
                    Cancel
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}

export default function CalendarPage() {
  return (
    <Suspense fallback={null}>
      <CalendarInner />
    </Suspense>
  );
}
