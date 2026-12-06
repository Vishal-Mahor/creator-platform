"use client";

import { Bookmark, FileText, X } from "lucide-react";
import { StatusBadge } from "@/components/common/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { pct } from "@/lib/utils";
import type { IdeaStatus, TrendIdea } from "@/types";

function Score({ label, value }: { label: string; value: number }) {
  return (
    <div className="min-w-[96px]">
      <div className="mb-1 flex justify-between text-xs text-muted-foreground">
        <span>{label}</span>
        <span>{pct(value)}</span>
      </div>
      <div className="h-1.5 rounded-full bg-muted">
        <div className="h-full rounded-full bg-primary" style={{ width: pct(value) }} />
      </div>
    </div>
  );
}

interface IdeaCardProps {
  idea: TrendIdea;
  busy?: boolean;
  onStatus: (id: string, status: IdeaStatus) => void;
  onGenerate: (idea: TrendIdea) => void;
}

export function IdeaCard({ idea, busy, onStatus, onGenerate }: IdeaCardProps) {
  return (
    <Card>
      <CardContent className="flex flex-col gap-4 pt-5 md:flex-row md:items-center">
        <div className="min-w-0 flex-1">
          <div className="mb-1 flex flex-wrap items-center gap-2">
            <h3 className="font-semibold">{idea.title}</h3>
            <StatusBadge status={idea.status} />
            <Badge variant="outline">{idea.sourceType.replace("_", " ")}</Badge>
          </div>
          <p className="text-sm text-muted-foreground">{idea.description}</p>
        </div>
        <div className="flex gap-4">
          <Score label="Relevance" value={idea.relevanceScore} />
          <Score label="Performance" value={idea.performanceScore} />
        </div>
        <div className="flex gap-2">
          {idea.status !== "saved" && idea.status !== "scripted" && (
            <Button variant="outline" size="sm" disabled={busy} onClick={() => onStatus(idea.id, "saved")}>
              <Bookmark className="h-4 w-4" aria-hidden /> Save
            </Button>
          )}
          {idea.status !== "dismissed" && idea.status !== "scripted" && (
            <Button variant="ghost" size="sm" disabled={busy} onClick={() => onStatus(idea.id, "dismissed")} aria-label={`Dismiss ${idea.title}`}>
              <X className="h-4 w-4" aria-hidden />
            </Button>
          )}
          <Button size="sm" disabled={busy} onClick={() => onGenerate(idea)}>
            <FileText className="h-4 w-4" aria-hidden /> Script
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
