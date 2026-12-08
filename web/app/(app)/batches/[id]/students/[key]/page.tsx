"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Breadcrumbs } from "@/components/app-shell";
import { ScoreBadge, ScoreText } from "@/components/score-badge";
import { ReviewChip } from "@/components/status-chip";
import { Card, Empty, ErrorState, Loading, PageHeader, SectionTitle, Tag } from "@/components/ui";
import { api } from "@/lib/api";
import { count } from "@/lib/format";
import { useQuery } from "@/lib/use-query";

function decode(value: string): string {
  try {
    return decodeURIComponent(value);
  } catch {
    return value; // a stray % in a student key: use it as is
  }
}

export default function StudentPage() {
  const params = useParams<{ id: string; key: string }>();
  const batchId = Number(params.id);
  const key = decode(params.key);
  const student = useQuery(`student:${batchId}:${key}`, () => api.batches.student(batchId, key));

  if (student.error) return <ErrorState error={student.error} onRetry={student.reload} />;
  if (!student.data) return <Loading label="Loading student…" />;
  const { submission: s, pairs, cluster_id: cluster } = student.data;
  const flagged = pairs.filter((p) => p.flagged).length;

  return (
    <>
      <PageHeader
        eyebrow={
          <Breadcrumbs
            trail={[
              { label: "Courses", href: "/" },
              { label: `Batch #${batchId}`, href: `/batches/${batchId}` },
              { label: s.student_key },
            ]}
          />
        }
        title={<span className="num">{s.student_key}</span>}
      />

      <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Fact label="Lines of code">{count(s.loc)}</Fact>
        <Fact label="Files">{count(s.files.length)}</Fact>
        <Fact label="Flagged pairs" note={`of ${count(pairs.length)} compared`}>
          {count(flagged)}
        </Fact>
        <Fact label="Copy cluster">
          {cluster === null ? <span className="text-lg font-medium">None</span> : <span className="text-lg font-medium">Member of a cluster</span>}
        </Fact>
      </div>
      {s.parse_ok === false && (
        <p role="note" className="mb-6 rounded-md border border-amber bg-amber-wash px-3 py-2 text-sm text-amber-ink">
          Some of this student&apos;s files had parse errors, so their scores may understate similarity.
        </p>
      )}

      <section>
        <SectionTitle>All pairs involving this student</SectionTitle>
        {pairs.length === 0 ? (
          <Empty>No pairs were compared for this student. They may have been judged too dissimilar to everyone else to compare.</Empty>
        ) : (
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">Pairs involving {s.student_key}, highest score first</caption>
              <thead className="border-b border-rule text-left text-xs uppercase tracking-wider text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2 font-medium">Compared with</th>
                  <th scope="col" className="px-3 py-2 font-medium">Final</th>
                  <th scope="col" className="px-3 py-2 font-medium">Tokens</th>
                  <th scope="col" className="px-3 py-2 font-medium">Structure</th>
                  <th scope="col" className="px-3 py-2 font-medium">Semantic</th>
                  <th scope="col" className="px-3 py-2 font-medium">Review</th>
                </tr>
              </thead>
              <tbody>
                {pairs.map((p) => {
                  const other = p.student_a === s.student_key ? p.student_b : p.student_a;
                  return (
                    <tr key={p.id} className="border-b border-rule last:border-0 hover:bg-wash/60">
                      <td className="px-4 py-2.5">
                        <Link href={`/pairs/${p.id}`} className="num font-medium underline decoration-rule underline-offset-2 hover:decoration-ink">
                          {other}
                        </Link>
                      </td>
                      <td className="px-3 py-2.5"><ScoreBadge score={p.scores.final} flagged={p.flagged} size="sm" /></td>
                      <td className="px-3 py-2.5"><ScoreText score={p.scores.winnow} /></td>
                      <td className="px-3 py-2.5"><ScoreText score={p.scores.ast} /></td>
                      <td className="px-3 py-2.5"><ScoreText score={p.scores.embed} /></td>
                      <td className="px-3 py-2.5"><ReviewChip status={p.review_status} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </Card>
        )}
      </section>

      <section className="mt-8">
        <SectionTitle>Files</SectionTitle>
        {s.files.length === 0 ? (
          <Empty>No source files were kept for this student.</Empty>
        ) : (
          <ul className="space-y-1.5">
            {s.files.map((f) => (
              <li key={f.path} className="num flex items-center gap-3 text-sm">
                {f.path} <Tag>{f.content.split("\n").length} lines</Tag>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}

function Fact({ label, note, children }: { label: string; note?: string; children: React.ReactNode }) {
  return (
    <Card className="p-4">
      <p className="text-xs font-medium uppercase tracking-wider text-muted">{label}</p>
      <p className="num mt-1 text-3xl font-semibold tracking-tight">{children}</p>
      {note && <p className="mt-1 text-xs text-muted">{note}</p>}
    </Card>
  );
}
