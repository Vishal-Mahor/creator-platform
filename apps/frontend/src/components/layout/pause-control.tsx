"use client";

import { useState } from "react";
import { PauseCircle, PlayCircle } from "lucide-react";
import { ErrorNote } from "@/components/common/empty-state";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { useSettings, useUpdateSettings } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";

/** Global publishing kill switch. Pausing is instant; resuming asks for confirmation. */
export function PauseControl({ variant = "header" }: { variant?: "header" | "banner" }) {
  const settings = useSettings();
  const update = useUpdateSettings();
  const [confirming, setConfirming] = useState(false);
  const paused = settings.data?.publishingPaused ?? true;

  if (!settings.data) return null;

  const onClick = () => (paused ? setConfirming(true) : update.mutate({ publishingPaused: true }));

  return (
    <>
      <Button
        variant={paused ? "outline" : "secondary"}
        size="sm"
        onClick={onClick}
        disabled={update.isPending}
        className={variant === "banner" ? "border-warning/50" : undefined}
      >
        {paused ? <PlayCircle className="h-4 w-4" aria-hidden /> : <PauseCircle className="h-4 w-4" aria-hidden />}
        {paused ? "Resume publishing" : "Pause publishing"}
      </Button>
      <Dialog
        open={confirming}
        onClose={() => setConfirming(false)}
        title="Resume publishing?"
        description="Approved posts that are due will be published to your connected accounts."
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirming(false)}>Cancel</Button>
            <Button
              onClick={() => update.mutate({ publishingPaused: false }, { onSuccess: () => setConfirming(false) })}
              disabled={update.isPending}
            >
              Resume
            </Button>
          </>
        }
      >
        <ErrorNote message={update.error ? errorMessage(update.error) : null} />
      </Dialog>
    </>
  );
}
