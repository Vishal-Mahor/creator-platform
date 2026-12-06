"use client";

import { useRouter } from "next/navigation";
import { LogOut, Loader2 } from "lucide-react";
import { PauseControl } from "@/components/layout/pause-control";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { usePublishing, useSettings, useVideos } from "@/hooks/use-api";
import { USE_MOCKS } from "@/lib/config";
import { signOut } from "@/services/auth";

export function Header() {
  const router = useRouter();
  const videos = useVideos();
  const publishing = usePublishing();
  const settings = useSettings();

  const running =
    (videos.data ?? []).filter((v) => v.status === "queued" || v.status === "rendering").length +
    (publishing.data ?? []).filter((p) => ["queued", "uploading", "processing", "publishing"].includes(p.status)).length;

  return (
    <header className="flex h-14 items-center justify-between border-b border-border px-6">
      <div className="flex items-center gap-2">
        {USE_MOCKS && <Badge variant="warning">Mock data</Badge>}
        {settings.data && (
          <Badge variant={settings.data.publishingPaused ? "warning" : "success"}>
            {settings.data.publishingPaused ? "Publishing paused" : "Publishing live"}
          </Badge>
        )}
      </div>
      <div className="flex items-center gap-3">
        {running > 0 && (
          <span className="flex items-center gap-1.5 text-sm text-muted-foreground" aria-live="polite">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> {running} running
          </span>
        )}
        <PauseControl />
        <Button
          variant="ghost"
          size="icon"
          aria-label="Sign out"
          onClick={async () => {
            await signOut();
            router.push("/login");
          }}
        >
          <LogOut className="h-4 w-4" aria-hidden />
        </Button>
      </div>
    </header>
  );
}
