"use client";

import { useRouter } from "next/navigation";
import { Radar } from "lucide-react";
import { EmptyState, ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { IdeaCard } from "@/components/ideas/idea-card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useDiscover, useGenerateScript, useIdeas, useSetIdeaStatus } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import type { TrendIdea } from "@/types";

export default function DiscoverPage() {
  const router = useRouter();
  const ideas = useIdeas();
  const discover = useDiscover();
  const setStatus = useSetIdeaStatus();
  const generate = useGenerateScript();

  const list = (ideas.data ?? []).filter((i) => i.status === "new").sort((a, b) => b.relevanceScore - a.relevanceScore);

  async function onGenerate(idea: TrendIdea) {
    const script = await generate.mutateAsync({
      topic: idea.title,
      ideaId: idea.id,
      durationSeconds: 30,
      style: "educational",
      language: "en",
    });
    router.push(`/scripts/${script.id}`);
  }

  const error = discover.error ?? setStatus.error ?? generate.error;

  return (
    <>
      <PageHeader
        title="Discover"
        description="Ranked topic ideas from your sources. Save the good ones or turn them straight into a script."
        actions={
          <Button onClick={() => discover.mutate(undefined)} disabled={discover.isPending}>
            <Radar className="h-4 w-4" aria-hidden /> {discover.isPending ? "Searching..." : "Discover trends"}
          </Button>
        }
      />
      {error && <div className="mb-4"><ErrorNote message={errorMessage(error)} /></div>}
      <div className="space-y-3">
        {ideas.isLoading && [0, 1, 2].map((i) => <Skeleton key={i} className="h-24" />)}
        {!ideas.isLoading && list.length === 0 && (
          <EmptyState title="No new ideas" description="Run discovery to fetch fresh topics." />
        )}
        {list.map((idea) => (
          <IdeaCard
            key={idea.id}
            idea={idea}
            busy={setStatus.isPending || generate.isPending}
            onStatus={(id, status) => setStatus.mutate({ id, status })}
            onGenerate={onGenerate}
          />
        ))}
      </div>
    </>
  );
}
