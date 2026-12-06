"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { EmptyState, ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { IdeaCard } from "@/components/ideas/idea-card";
import { TabBar } from "@/components/ui/tabs";
import { useGenerateScript, useIdeas, useSetIdeaStatus } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import type { IdeaStatus, TrendIdea } from "@/types";

type Filter = Extract<IdeaStatus, "saved" | "scripted" | "dismissed">;

export default function IdeasPage() {
  const router = useRouter();
  const ideas = useIdeas();
  const setStatus = useSetIdeaStatus();
  const generate = useGenerateScript();
  const [filter, setFilter] = useState<Filter>("saved");

  const all = ideas.data ?? [];
  const count = (s: Filter) => all.filter((i) => i.status === s).length;
  const list = all.filter((i) => i.status === filter);

  async function onGenerate(idea: TrendIdea) {
    const script = await generate.mutateAsync({ topic: idea.title, ideaId: idea.id, durationSeconds: 30, style: "educational", language: "en" });
    router.push(`/scripts/${script.id}`);
  }

  const error = setStatus.error ?? generate.error;

  return (
    <>
      <PageHeader title="Ideas" description="Saved topics and the ones you have already turned into scripts." />
      <div className="mb-4">
        <TabBar
          value={filter}
          onChange={setFilter}
          tabs={[
            { id: "saved", label: "Saved", count: count("saved") },
            { id: "scripted", label: "Scripted", count: count("scripted") },
            { id: "dismissed", label: "Dismissed", count: count("dismissed") },
          ]}
        />
      </div>
      {error && <div className="mb-4"><ErrorNote message={errorMessage(error)} /></div>}
      <div className="space-y-3">
        {list.length === 0 && !ideas.isLoading && <EmptyState title={`No ${filter} ideas`} />}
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
