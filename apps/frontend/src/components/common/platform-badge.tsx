import { Camera, Youtube } from "lucide-react";
import type { Platform } from "@/types";

export function PlatformLabel({ platform }: { platform: Platform }) {
  const Icon = platform === "instagram" ? Camera : Youtube;
  return (
    <span className="inline-flex items-center gap-1.5 text-sm">
      <Icon className="h-4 w-4 text-muted-foreground" aria-hidden />
      {platform === "instagram" ? "Instagram" : "YouTube"}
    </span>
  );
}
