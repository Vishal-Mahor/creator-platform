"use client";

import { useState } from "react";
import { RotateCcw, Send } from "lucide-react";
import { EmptyState, ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { PlatformLabel } from "@/components/common/platform-badge";
import { StatusBadge } from "@/components/common/status-badge";
import { PauseControl } from "@/components/layout/pause-control";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Label, Select } from "@/components/ui/input";
import { useAccounts, useDrafts, usePublishNow, usePublishing, useRetryPublishing, useSettings } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import { relativeTime } from "@/lib/utils";
import type { Draft } from "@/types";

export default function PublishingPage() {
  const settings = useSettings();
  const drafts = useDrafts();
  const accounts = useAccounts();
  const jobs = usePublishing();
  const publish = usePublishNow();
  const retry = useRetryPublishing();
  const [target, setTarget] = useState<Draft | null>(null);
  const [accountId, setAccountId] = useState("");

  const paused = settings.data?.publishingPaused ?? true;
  const approved = (drafts.data ?? []).filter((d) => d.status === "approved");
  const usable = (accounts.data ?? []).filter((a) => a.status === "active" || a.status === "expiring");
  const selectedAccount = accountId || usable[0]?.id || "";
  const account = usable.find((a) => a.id === selectedAccount);

  return (
    <>
      <PageHeader title="Publishing" description="Manual publishing and the history of every attempt." actions={<PauseControl />} />

      {paused && (
        <Card className="mb-6 border-warning/40">
          <CardContent className="pt-5 text-sm">Publishing is paused, so Publish now and Retry are disabled until you resume.</CardContent>
        </Card>
      )}

      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Publish now</CardTitle>
          <CardDescription>Approved drafts only. You confirm the exact video and account before anything is posted.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {approved.length === 0 && <EmptyState title="No approved drafts" />}
          {approved.map((d) => (
            <div key={d.id} className="flex items-center justify-between gap-3 rounded-md border border-border p-3">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">{d.title}</p>
                <p className="truncate text-xs text-muted-foreground">{d.caption}</p>
              </div>
              <Button size="sm" disabled={paused || usable.length === 0} onClick={() => { setTarget(d); publish.reset(); }}>
                <Send className="h-4 w-4" aria-hidden /> Publish now
              </Button>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>History</CardTitle></CardHeader>
        <CardContent>
          {!jobs.isLoading && (jobs.data ?? []).length === 0 && <EmptyState title="Nothing published yet" />}
          {retry.error && <div className="mb-3"><ErrorNote message={errorMessage(retry.error)} /></div>}
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-muted-foreground">
                <tr>
                  <th className="pb-2 pr-4 font-medium">Video</th>
                  <th className="pb-2 pr-4 font-medium">Platform</th>
                  <th className="pb-2 pr-4 font-medium">Status</th>
                  <th className="pb-2 pr-4 font-medium">Attempts</th>
                  <th className="pb-2 pr-4 font-medium">Updated</th>
                  <th className="pb-2 font-medium"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {(jobs.data ?? []).map((j) => (
                  <tr key={j.id} className="border-t border-border align-top">
                    <td className="py-3 pr-4">
                      <p className="font-medium">{j.title}</p>
                      {j.errorMessage && <p className="mt-0.5 text-xs text-destructive">{j.errorMessage}</p>}
                      {j.externalPostId && <p className="mt-0.5 text-xs text-muted-foreground">Post ID {j.externalPostId}</p>}
                    </td>
                    <td className="py-3 pr-4"><PlatformLabel platform={j.platform} /></td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={j.status} />
                      {j.dryRun && <span className="ml-2 text-xs text-muted-foreground" title="Nothing was posted to the platform">dry run</span>}
                    </td>
                    <td className="py-3 pr-4">{j.attempts}</td>
                    <td className="py-3 pr-4 text-muted-foreground">{relativeTime(j.updatedAt)}</td>
                    <td className="py-3">
                      {(j.status === "failed" || j.status === "unknown") && (
                        <Button size="sm" variant="outline" disabled={paused || retry.isPending} onClick={() => retry.mutate(j.id)}>
                          <RotateCcw className="h-4 w-4" aria-hidden /> Retry
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <Dialog
        open={target !== null}
        onClose={() => setTarget(null)}
        title="Publish this video?"
        description="This posts publicly to the selected account."
        footer={
          <>
            <Button variant="ghost" onClick={() => setTarget(null)}>Cancel</Button>
            <Button
              disabled={!target || !selectedAccount || publish.isPending}
              onClick={() => target && publish.mutate({ draftId: target.id, socialAccountId: selectedAccount }, { onSuccess: () => setTarget(null) })}
            >
              {publish.isPending ? "Publishing..." : "Publish"}
            </Button>
          </>
        }
      >
        {target && (
          <div className="space-y-4 text-sm">
            <div>
              <p className="font-medium">{target.title}</p>
              <p className="mt-1 text-muted-foreground">{target.caption}</p>
            </div>
            <div>
              <Label htmlFor="pub-account">Account</Label>
              <Select id="pub-account" value={selectedAccount} onChange={(e) => setAccountId(e.target.value)}>
                {usable.map((a) => <option key={a.id} value={a.id}>{a.accountName} ({a.platform})</option>)}
              </Select>
              {account?.status === "expiring" && <p className="mt-1 text-xs text-warning">This connection expires soon.</p>}
            </div>
            <ErrorNote message={publish.error ? errorMessage(publish.error) : null} />
          </div>
        )}
      </Dialog>
    </>
  );
}
