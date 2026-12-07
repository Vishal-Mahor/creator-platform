import { Play } from "lucide-react";
import { API_BASE_URL, USE_MOCKS } from "@/lib/config";
import { cn, formatDuration } from "@/lib/utils";
import type { Video } from "@/types";

/** 9:16 preview. Mock mode shows a placeholder; real mode streams from the backend (Range supported). */
export function VideoPreview({ video, className }: { video: Pick<Video, "id" | "title" | "durationSeconds" | "status" | "hasMedia">; className?: string }) {
  return (
    <div className={cn("relative aspect-[9/16] w-full overflow-hidden rounded-lg border border-border bg-gradient-to-b from-primary/30 via-background to-background", className)}>
      {!USE_MOCKS && video.status === "ready" && video.hasMedia ? (
        <video className="h-full w-full object-cover" controls preload="metadata" src={`${API_BASE_URL}/videos/${video.id}/stream`} />
      ) : (
        <div className="flex h-full flex-col items-center justify-center gap-3 p-4 text-center">
          <span className="rounded-full bg-primary/20 p-3 text-primary">
            <Play className="h-6 w-6" aria-hidden />
          </span>
          <p className="text-sm font-medium leading-snug">{video.title}</p>
          <p className="text-xs text-muted-foreground">
            {video.durationSeconds ? formatDuration(video.durationSeconds) : "--:--"} · preview placeholder
          </p>
        </div>
      )}
    </div>
  );
}
