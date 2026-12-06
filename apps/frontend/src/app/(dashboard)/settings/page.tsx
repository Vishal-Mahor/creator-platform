"use client";

import { useState } from "react";
import { Camera, Youtube } from "lucide-react";
import { EmptyState, ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { StatusBadge } from "@/components/common/status-badge";
import { PauseControl } from "@/components/layout/pause-control";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { TabBar } from "@/components/ui/tabs";
import { useAccounts, useConnectAccount, useDisconnectAccount, useSettings, useUpdateSettings } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import { formatDateTime } from "@/lib/utils";
import type { AppSettings, MissedPolicy, Platform } from "@/types";

type Tab = "ai" | "publishing" | "accounts";

function AiTab({ settings }: { settings: AppSettings }) {
  const update = useUpdateSettings();
  const setProvider = (id: string, patch: Partial<AppSettings["providers"][number]>) =>
    update.mutate({ providers: settings.providers.map((p) => (p.id === id ? { ...p, ...patch } : p)) });

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Privacy</CardTitle>
          <CardDescription>Cloud providers never receive content unless you allow it here.</CardDescription>
        </CardHeader>
        <CardContent className="flex items-center justify-between gap-4">
          <div>
            <p className="text-sm font-medium">Allow cloud AI providers</p>
            <p className="text-xs text-muted-foreground">Scripts and research prompts may leave this machine when enabled.</p>
          </div>
          <Switch aria-label="Allow cloud AI providers" checked={settings.cloudAiAllowed} onCheckedChange={(v) => update.mutate({ cloudAiAllowed: v })} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Providers</CardTitle>
          <CardDescription>API keys are stored on the backend and never shown here.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div>
            <Label htmlFor="default-provider">Default provider</Label>
            <Select id="default-provider" value={settings.defaultProvider} onChange={(e) => update.mutate({ defaultProvider: e.target.value })}>
              {settings.providers.filter((p) => p.enabled).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </Select>
          </div>
          {settings.providers.map((p) => {
            const blocked = !p.local && !settings.cloudAiAllowed;
            return (
              <div key={p.id} className="grid gap-3 rounded-md border border-border p-3 md:grid-cols-[1fr_220px_auto] md:items-center">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium">{p.name}</span>
                  <Badge variant={p.local ? "success" : "neutral"}>{p.local ? "Local" : "Cloud"}</Badge>
                </div>
                <Input
                  aria-label={`${p.name} model`}
                  placeholder="Model name"
                  defaultValue={p.model}
                  onBlur={(e) => e.target.value !== p.model && setProvider(p.id, { model: e.target.value })}
                />
                <div className="flex items-center gap-2">
                  <Switch
                    aria-label={`Enable ${p.name}`}
                    checked={p.enabled && !blocked}
                    disabled={blocked}
                    onCheckedChange={(v) => setProvider(p.id, { enabled: v })}
                  />
                  {blocked && <span className="text-xs text-muted-foreground">Needs cloud AI allowed</span>}
                </div>
              </div>
            );
          })}
          <ErrorNote message={update.error ? errorMessage(update.error) : null} />
        </CardContent>
      </Card>
    </div>
  );
}

function PublishingTab({ settings }: { settings: AppSettings }) {
  const update = useUpdateSettings();
  return (
    <Card>
      <CardHeader>
        <CardTitle>Publishing safety</CardTitle>
        <CardDescription>Guards that apply to every platform.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="flex items-center justify-between gap-4">
          <div>
            <p className="text-sm font-medium">Global pause</p>
            <p className="text-xs text-muted-foreground">Stops all publishing immediately, including scheduled posts.</p>
          </div>
          <PauseControl />
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          <div>
            <Label htmlFor="cap">Daily posts per platform</Label>
            <Input id="cap" type="number" min={1} max={10} defaultValue={settings.dailyPublishCap}
              onBlur={(e) => update.mutate({ dailyPublishCap: Math.min(10, Math.max(1, Number(e.target.value) || 1)) })} />
          </div>
          <div>
            <Label htmlFor="missed">If a post is missed</Label>
            <Select id="missed" value={settings.missedPolicy} onChange={(e) => update.mutate({ missedPolicy: e.target.value as MissedPolicy })}>
              <option value="publish_if_within_grace">Publish if within grace window</option>
              <option value="require_confirmation">Ask me first</option>
              <option value="skip">Skip it</option>
            </Select>
          </div>
          <div>
            <Label htmlFor="grace">Grace window (minutes)</Label>
            <Input id="grace" type="number" min={0} max={720} defaultValue={settings.graceWindowMinutes}
              onBlur={(e) => update.mutate({ graceWindowMinutes: Math.max(0, Number(e.target.value) || 0) })} />
          </div>
        </div>
        <ErrorNote message={update.error ? errorMessage(update.error) : null} />
      </CardContent>
    </Card>
  );
}

function AccountsTab() {
  const accounts = useAccounts();
  const connect = useConnectAccount();
  const disconnect = useDisconnectAccount();

  function onConnect(platform: Platform) {
    connect.mutate(platform, {
      onSuccess: (res) => {
        if (res.redirectUrl) window.location.href = res.redirectUrl;
      },
    });
  }

  return (
    <div className="grid gap-4 md:grid-cols-2">
      {(["instagram", "youtube"] as Platform[]).map((platform) => {
        const list = (accounts.data ?? []).filter((a) => a.platform === platform);
        const Icon = platform === "instagram" ? Camera : Youtube;
        return (
          <Card key={platform}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 capitalize"><Icon className="h-5 w-5" aria-hidden /> {platform === "youtube" ? "YouTube Shorts" : "Instagram Reels"}</CardTitle>
              <CardDescription>{platform === "instagram" ? "Requires a professional (Business or Creator) account." : "Uploads use the YouTube Data API."}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {accounts.isLoading && <Skeleton className="h-16" />}
              {!accounts.isLoading && list.length === 0 && <EmptyState title="Not connected" />}
              {list.map((a) => (
                <div key={a.id} className="rounded-md border border-border p-3 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{a.accountName}</span>
                    <StatusBadge status={a.status} />
                  </div>
                  {a.tokenExpiresAt && <p className="mt-1 text-xs text-muted-foreground">Connection valid until {formatDateTime(a.tokenExpiresAt)}</p>}
                  <Button variant="ghost" size="sm" className="mt-2 px-0 text-destructive" disabled={disconnect.isPending} onClick={() => disconnect.mutate(a.id)}>
                    Disconnect
                  </Button>
                </div>
              ))}
              {list.length === 0 && (
                <Button disabled={connect.isPending} onClick={() => onConnect(platform)}>Connect {platform === "youtube" ? "YouTube" : "Instagram"}</Button>
              )}
            </CardContent>
          </Card>
        );
      })}
      <div className="md:col-span-2">
        <ErrorNote message={connect.error ? errorMessage(connect.error) : disconnect.error ? errorMessage(disconnect.error) : null} />
      </div>
    </div>
  );
}

export default function SettingsPage() {
  const settings = useSettings();
  const [tab, setTab] = useState<Tab>("ai");

  return (
    <>
      <PageHeader title="Settings" description="AI providers, publishing safety and connected accounts." />
      <div className="mb-6">
        <TabBar
          value={tab}
          onChange={setTab}
          tabs={[
            { id: "ai", label: "AI providers" },
            { id: "publishing", label: "Publishing" },
            { id: "accounts", label: "Social accounts" },
          ]}
        />
      </div>
      {settings.isLoading && <Skeleton className="h-64" />}
      {settings.data && tab === "ai" && <AiTab settings={settings.data} />}
      {settings.data && tab === "publishing" && <PublishingTab settings={settings.data} />}
      {tab === "accounts" && <AccountsTab />}
    </>
  );
}
