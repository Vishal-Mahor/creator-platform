"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Wand2 } from "lucide-react";
import { EmptyState, ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { StatusBadge } from "@/components/common/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { useGenerateScript, useScripts } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import { formatDuration, relativeTime } from "@/lib/utils";

export default function ScriptsPage() {
  const router = useRouter();
  const scripts = useScripts();
  const generate = useGenerateScript();
  const [topic, setTopic] = useState("");
  const [duration, setDuration] = useState(30);
  const [style, setStyle] = useState("educational");

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!topic.trim()) return;
    const script = await generate.mutateAsync({ topic: topic.trim(), durationSeconds: duration, style, language: "en" });
    router.push(`/scripts/${script.id}`);
  }

  return (
    <>
      <PageHeader title="Scripts" description="Generate a script from a topic, then edit it before rendering." />
      <Card className="mb-6">
        <CardHeader>
          <CardTitle>New script</CardTitle>
          <CardDescription>Uses your default AI provider (local unless you enabled cloud in Settings).</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="grid gap-4 md:grid-cols-[1fr_140px_160px_auto] md:items-end">
            <div>
              <Label htmlFor="topic">Topic</Label>
              <Input id="topic" placeholder="e.g. How Redis caching works" value={topic} onChange={(e) => setTopic(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="duration">Length</Label>
              <Select id="duration" value={duration} onChange={(e) => setDuration(Number(e.target.value))}>
                {[20, 30, 45, 60].map((s) => <option key={s} value={s}>{s} seconds</option>)}
              </Select>
            </div>
            <div>
              <Label htmlFor="style">Style</Label>
              <Select id="style" value={style} onChange={(e) => setStyle(e.target.value)}>
                <option value="educational">Educational</option>
                <option value="story">Story</option>
                <option value="myth_busting">Myth busting</option>
              </Select>
            </div>
            <Button type="submit" disabled={generate.isPending || !topic.trim()}>
              <Wand2 className="h-4 w-4" aria-hidden /> {generate.isPending ? "Generating..." : "Generate"}
            </Button>
          </form>
          {generate.error && <div className="mt-3"><ErrorNote message={errorMessage(generate.error)} /></div>}
        </CardContent>
      </Card>

      <div className="space-y-3">
        {!scripts.isLoading && (scripts.data ?? []).length === 0 && <EmptyState title="No scripts yet" description="Generate your first script above." />}
        {(scripts.data ?? []).map((s) => (
          <Link key={s.id} href={`/scripts/${s.id}`}>
            <Card className="transition-colors hover:border-primary/50">
              <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-5">
                <div className="min-w-0">
                  <p className="truncate font-medium">{s.title}</p>
                  <p className="truncate text-sm text-muted-foreground">{s.hook}</p>
                </div>
                <div className="flex items-center gap-3 text-sm text-muted-foreground">
                  <span>{formatDuration(s.durationSeconds)}</span>
                  <span>v{s.version}</span>
                  <span>{relativeTime(s.createdAt)}</span>
                  <StatusBadge status={s.status} />
                </div>
              </CardContent>
            </Card>
          </Link>
        ))}
      </div>
    </>
  );
}
