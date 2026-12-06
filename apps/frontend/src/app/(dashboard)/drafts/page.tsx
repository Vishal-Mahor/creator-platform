"use client";

import { useState } from "react";
import Link from "next/link";
import { Check, X } from "lucide-react";
import { EmptyState, ErrorNote } from "@/components/common/empty-state";
import { PageHeader } from "@/components/common/page-header";
import { StatusBadge } from "@/components/common/status-badge";
import { VideoPreview } from "@/components/video/video-preview";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Label, Textarea } from "@/components/ui/input";
import { TabBar } from "@/components/ui/tabs";
import { useApproveDraft, useDrafts, useRejectDraft, useUpdateDraft, useVideos } from "@/hooks/use-api";
import { errorMessage } from "@/lib/errors";
import type { Draft, DraftStatus } from "@/types";

type Filter = DraftStatus | "all";

function DraftCard({ draft }: { draft: Draft }) {
  const videos = useVideos();
  const approve = useApproveDraft();
  const reject = useRejectDraft();
  const update = useUpdateDraft();
  const [caption, setCaption] = useState(draft.caption);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const video = videos.data?.find((v) => v.id === draft.videoId);
  const error = approve.error ?? reject.error ?? update.error;

  return (
    <Card>
      <CardContent className="grid gap-4 pt-5 sm:grid-cols-[120px_1fr]">
        {video ? <VideoPreview video={video} className="max-h-52" /> : <div className="aspect-[9/16] rounded-lg bg-muted" />}
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-semibold">{draft.title}</h3>
            <StatusBadge status={draft.status} />
          </div>
          <div>
            <Label htmlFor={`cap-${draft.id}`}>Caption</Label>
            <Textarea id={`cap-${draft.id}`} value={caption} onChange={(e) => setCaption(e.target.value)} />
            {caption !== draft.caption && (
              <div className="mt-2 flex items-center gap-2">
                <Button size="sm" variant="outline" disabled={update.isPending} onClick={() => update.mutate({ id: draft.id, patch: { caption } })}>
                  Save caption
                </Button>
                {draft.status === "approved" && <span className="text-xs text-warning">Editing sends this back to review.</span>}
              </div>
            )}
          </div>
          {draft.status === "rejected" && draft.rejectionReason && (
            <p className="text-sm text-destructive">Rejected: {draft.rejectionReason}</p>
          )}
          <ErrorNote message={error ? errorMessage(error) : null} />
          <div className="flex flex-wrap gap-2">
            {draft.status === "pending_review" && (
              <>
                <Button variant="success" size="sm" disabled={approve.isPending} onClick={() => approve.mutate(draft.id)}>
                  <Check className="h-4 w-4" aria-hidden /> Approve
                </Button>
                <Button variant="outline" size="sm" onClick={() => setRejecting(true)}>
                  <X className="h-4 w-4" aria-hidden /> Reject
                </Button>
              </>
            )}
            {draft.status === "approved" && (
              <>
                <Link href={`/calendar?draft=${draft.id}`} className={buttonVariants({ size: "sm" })}>Schedule</Link>
                <Link href="/publishing" className={buttonVariants({ size: "sm", variant: "outline" })}>Publish now</Link>
              </>
            )}
            {draft.status === "rejected" && (
              <Button size="sm" variant="outline" disabled={approve.isPending} onClick={() => approve.mutate(draft.id)}>Approve anyway</Button>
            )}
          </div>
        </div>
      </CardContent>
      <Dialog
        open={rejecting}
        onClose={() => setRejecting(false)}
        title="Reject draft"
        description="The reason is saved and helps improve the next version."
        footer={
          <>
            <Button variant="ghost" onClick={() => setRejecting(false)}>Cancel</Button>
            <Button
              variant="destructive"
              disabled={!reason.trim() || reject.isPending}
              onClick={() => reject.mutate({ id: draft.id, reason }, { onSuccess: () => { setRejecting(false); setReason(""); } })}
            >
              Reject
            </Button>
          </>
        }
      >
        <Label htmlFor={`reason-${draft.id}`}>Reason</Label>
        <Textarea id={`reason-${draft.id}`} value={reason} onChange={(e) => setReason(e.target.value)} />
      </Dialog>
    </Card>
  );
}

export default function DraftsPage() {
  const drafts = useDrafts();
  const [filter, setFilter] = useState<Filter>("pending_review");
  const all = drafts.data ?? [];
  const count = (s: DraftStatus) => all.filter((d) => d.status === s).length;
  const list = filter === "all" ? all : all.filter((d) => d.status === filter);

  return (
    <>
      <PageHeader title="Drafts" description="Nothing is published until you approve it. Editing an approved draft sends it back to review." />
      <div className="mb-4">
        <TabBar
          value={filter}
          onChange={setFilter}
          tabs={[
            { id: "pending_review", label: "Pending", count: count("pending_review") },
            { id: "approved", label: "Approved", count: count("approved") },
            { id: "rejected", label: "Rejected", count: count("rejected") },
            { id: "all", label: "All", count: all.length },
          ]}
        />
      </div>
      <div className="space-y-4">
        {!drafts.isLoading && list.length === 0 && <EmptyState title="No drafts here" />}
        {list.map((d) => <DraftCard key={d.id} draft={d} />)}
      </div>
    </>
  );
}
