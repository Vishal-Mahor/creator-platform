"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Clapperboard, Plus, RefreshCw, Save, Trash2 } from "lucide-react";
import { ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { StatusBadge } from "@/components/common/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Textarea } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useRegenerateScript, useScript, useUpdateScript } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import { cn, formatDuration } from "@/lib/utils";
import type { Script, ScriptScene } from "@/types";

export default function ScriptEditorPage() {
  const { id } = useParams<{ id: string }>();
  const query = useScript(id);
  const update = useUpdateScript();
  const regenerate = useRegenerateScript();
  const [form, setForm] = useState<Script | null>(null);
  const data = query.data;

  useEffect(() => {
    if (data) setForm(data);
  }, [data]);

  if (query.isError) return <ErrorNote message={errorMessage(query.error)} />;
  if (!form) return <Skeleton className="h-96" />;

  const total = form.body.reduce((a, s) => a + s.durationSeconds, 0);
  const dirty = JSON.stringify(form) !== JSON.stringify(data);

  const setScene = (i: number, patch: Partial<ScriptScene>) =>
    setForm({ ...form, body: form.body.map((s, idx) => (idx === i ? { ...s, ...patch } : s)) });

  return (
    <>
      <PageHeader
        title={form.title}
        description={`Version ${form.version} · ${form.provider}/${form.model} · ${formatDuration(total)} total`}
        actions={
          <>
            <StatusBadge status={form.status} />
            <Button
              variant="outline"
              disabled={regenerate.isPending}
              onClick={() => regenerate.mutate(id)}
            >
              <RefreshCw className={cn("h-4 w-4", regenerate.isPending && "animate-spin")} aria-hidden /> Regenerate
            </Button>
            <Button
              disabled={!dirty || update.isPending}
              onClick={() =>
                update.mutate({
                  id,
                  patch: { title: form.title, hook: form.hook, body: form.body, callToAction: form.callToAction },
                })
              }
            >
              <Save className="h-4 w-4" aria-hidden /> {update.isPending ? "Saving..." : "Save"}
            </Button>
            <Link href={`/studio?script=${id}`} className={buttonVariants({ variant: "success" })}>
              <Clapperboard className="h-4 w-4" aria-hidden /> Render video
            </Link>
          </>
        }
      />
      {(update.error || regenerate.error) && (
        <div className="mb-4"><ErrorNote message={errorMessage(update.error ?? regenerate.error)} /></div>
      )}
      {dirty && <p className="mb-4 text-sm text-warning">You have unsaved changes. Regenerating replaces the current text.</p>}

      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="space-y-4">
          <Card>
            <CardContent className="space-y-4 pt-5">
              <div>
                <Label htmlFor="title">Title</Label>
                <Input id="title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
              </div>
              <div>
                <Label htmlFor="hook">Hook (first 2 seconds)</Label>
                <Textarea id="hook" value={form.hook} onChange={(e) => setForm({ ...form, hook: e.target.value })} />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle>Scenes</CardTitle>
              <Button
                size="sm"
                variant="outline"
                onClick={() => setForm({ ...form, body: [...form.body, { text: "", durationSeconds: 5 }] })}
              >
                <Plus className="h-4 w-4" aria-hidden /> Add scene
              </Button>
            </CardHeader>
            <CardContent className="space-y-3">
              {form.body.map((scene, i) => (
                <div key={i} className="grid gap-3 rounded-md border border-border p-3 md:grid-cols-[1fr_96px_auto]">
                  <div>
                    <Label htmlFor={`scene-${i}`}>Scene {i + 1}</Label>
                    <Textarea id={`scene-${i}`} value={scene.text} onChange={(e) => setScene(i, { text: e.target.value })} />
                  </div>
                  <div>
                    <Label htmlFor={`dur-${i}`}>Seconds</Label>
                    <Input
                      id={`dur-${i}`}
                      type="number"
                      min={1}
                      max={30}
                      value={scene.durationSeconds}
                      onChange={(e) => setScene(i, { durationSeconds: Math.max(1, Number(e.target.value) || 1) })}
                    />
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="self-end"
                    aria-label={`Remove scene ${i + 1}`}
                    disabled={form.body.length <= 1}
                    onClick={() => setForm({ ...form, body: form.body.filter((_, idx) => idx !== i) })}
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-5">
              <Label htmlFor="cta">Call to action</Label>
              <Input id="cta" value={form.callToAction} onChange={(e) => setForm({ ...form, callToAction: e.target.value })} />
            </CardContent>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card>
            <CardHeader><CardTitle>Details</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex justify-between"><span className="text-muted-foreground">Language</span><span>{form.language}</span></div>
              <div className="flex justify-between"><span className="text-muted-foreground">Total length</span><span>{formatDuration(total)}</span></div>
              <div className="flex justify-between"><span className="text-muted-foreground">Target</span><span>20 to 60 s</span></div>
              {(total < 20 || total > 60) && <Badge variant="warning">Outside the 20 to 60 second target</Badge>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Citations</CardTitle></CardHeader>
            <CardContent className="text-sm text-muted-foreground">
              Sources and fact-check flags will appear here once the research stage exists (milestone M3).
            </CardContent>
          </Card>
        </aside>
      </div>
    </>
  );
}
