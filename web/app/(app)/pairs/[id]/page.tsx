"use client";

import { useParams } from "next/navigation";
import { Breadcrumbs } from "@/components/app-shell";
import { SideBySide } from "@/components/compare/side-by-side";
import { ReviewPanel } from "@/components/review-panel";
import { ScoreBadge } from "@/components/score-badge";
import { ScoreBars } from "@/components/score-bars";
import { ReviewChip } from "@/components/status-chip";
import { ButtonLink, Card, ErrorState, Loading, PageHeader, SectionTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";

export default function PairPage() {
  const id = Number(useParams<{ id: string }>().id);
  const pair = useQuery(`pair:${id}`, () => api.pairs.get(id));

  if (pair.error) return <ErrorState error={pair.error} onRetry={pair.reload} />;
  if (!pair.data) return <Loading label="Loading comparison…" />;
  const p = pair.data;

  return (
    <>
      <PageHeader
        eyebrow={
          <Breadcrumbs
            trail={[
              { label: "Courses", href: "/" },
              { label: `${p.course_code} · ${p.assignment_title}`, href: `/batches/${p.batch_id}` },
              { label: `Pair #${p.id}` },
            ]}
          />
        }
        title={
          <span className="flex flex-wrap items-center gap-3">
            <span className="num">{p.a.student_key}</span>
            <span aria-hidden="true" className="text-muted">↔</span>
            <span className="sr-only">and</span>
            <span className="num">{p.b.student_key}</span>
            <ScoreBadge score={p.scores.final} flagged={p.flagged} size="lg" />
            <ReviewChip status={p.review_status} />
          </span>
        }
        actions={<ButtonLink variant="secondary" href={`/pairs/${p.id}/report`}>Printable report</ButtonLink>}
      />

      <div className="mb-6 grid gap-4 lg:grid-cols-[1fr_20rem_22rem]">
        <Card className="p-5">
          <SectionTitle>Why it was flagged</SectionTitle>
          <p className="text-sm leading-relaxed">{p.explanation || "No explanation was recorded for this pair."}</p>
          {!p.flagged && <p className="mt-3 text-sm text-muted">This pair is below the flag threshold; it was scored but not flagged.</p>}
        </Card>
        <Card className="p-5">
          <SectionTitle>Scores</SectionTitle>
          <ScoreBars scores={p.scores} flagged={p.flagged} />
        </Card>
        <ReviewPanel
          key={p.id}
          pairId={p.id}
          status={p.review_status}
          note={p.review_note}
          onSaved={pair.reload}
        />
      </div>

      <SideBySide pair={p} />
    </>
  );
}
