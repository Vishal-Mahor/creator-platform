"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Clapperboard } from "lucide-react";
import { EmptyState, ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { StatusBadge } from "@/components/common/status-badge";
import { VideoPreview } from "@/components/video/video-preview";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { useRenderVideo, useScripts, useVideos } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import { formatDuration } from "@/lib/utils";

function StudioInner() {
  const params = useSearchParams();
  const scripts = useScripts();
  const videos = useVideos();
  const render = useRenderVideo();
  const [scriptId, setScriptId] = useState(params.get("script") ?? "");
  const [template, setTemplate] = useState("educational_vertical");
  const [voice, setVoice] = useState("default");
  const [captionStyle, setCaptionStyle] = useState("animated");

  const selected = scriptId || scripts.data?.[0]?.id || "";

  return (
    <>
      <PageHeader title="Video Studio" description="Turn a script into a 1080x1920 vertical video with narration and captions." />
      <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle>Render settings</CardTitle>
            <CardDescription>Output: MP4, H.264, 30 fps, 9:16</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <Label htmlFor="script">Script</Label>
              <Select id="script" value={selected} onChange={(e) => setScriptId(e.target.value)}>
                {(scripts.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>{s.title} (v{s.version})</option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="template">Template</Label>
              <Select id="template" value={template} onChange={(e) => setTemplate(e.target.value)}>
                <option value="educational_vertical">Educational (hook, explain, example, wrap-up)</option>
                <option value="code_walkthrough">Code walkthrough</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="voice">Voice</Label>
              <Select id="voice" value={voice} onChange={(e) => setVoice(e.target.value)}>
                <option value="default">Default</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="captions">Captions</Label>
              <Select id="captions" value={captionStyle} onChange={(e) => setCaptionStyle(e.target.value)}>
                <option value="animated">Animated</option>
                <option value="plain">Plain</option>
              </Select>
            </div>
            <Button
              className="w-full"
              disabled={!selected || render.isPending}
              onClick={() => render.mutate({ scriptId: selected, template, resolution: "1080x1920", voice, captionStyle })}
            >
              <Clapperboard className="h-4 w-4" aria-hidden /> {render.isPending ? "Starting..." : "Render video"}
            </Button>
            {render.error && <ErrorNote message={errorMessage(render.error)} />}
            {!scripts.isLoading && (scripts.data ?? []).length === 0 && (
              <p className="text-sm text-muted-foreground">
                You need a script first. <Link className="text-primary underline" href="/scripts">Create one</Link>.
              </p>
            )}
          </CardContent>
        </Card>

        <div>
          <h2 className="mb-3 text-sm font-medium text-muted-foreground">Renders</h2>
          {!videos.isLoading && (videos.data ?? []).length === 0 && <EmptyState title="No videos yet" />}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {(videos.data ?? []).map((v) => (
              <Card key={v.id}>
                <CardContent className="space-y-3 pt-5">
                  <VideoPreview video={v} className="max-h-72" />
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium">{v.title}</p>
                    <StatusBadge status={v.status} />
                  </div>
                  {v.status === "ready" ? (
                    <div className="flex items-center justify-between text-xs text-muted-foreground">
                      <span>{v.durationSeconds ? formatDuration(v.durationSeconds) : ""}</span>
                      <Link href="/drafts" className={buttonVariants({ variant: "outline", size: "sm" })}>Review draft</Link>
                    </div>
                  ) : (
                    <div className="space-y-1">
                      <Progress value={v.progress} />
                      <p className="text-xs text-muted-foreground">{v.progress}%</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}

export default function StudioPage() {
  return (
    <Suspense fallback={null}>
      <StudioInner />
    </Suspense>
  );
}
