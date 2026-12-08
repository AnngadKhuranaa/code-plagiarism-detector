"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { LogoMark } from "@/components/logo";
import { ScoreBars } from "@/components/score-bars";
import { ReviewChip } from "@/components/status-chip";
import { Button, ErrorState, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { detectorLabel, excerpt, lineRange } from "@/lib/regions";
import type { PairDetail, Region, Submission } from "@/lib/types";
import { useQuery } from "@/lib/use-query";

/** Clean, paper-first layout. Screen chrome is hidden by the `print:` utilities and @media print. */
export default function ReportPage() {
  const id = Number(useParams<{ id: string }>().id);
  const pair = useQuery(`pair:${id}`, () => api.pairs.get(id));

  if (pair.error) return <ErrorState error={pair.error} onRetry={pair.reload} />;
  if (!pair.data) return <Loading label="Preparing report…" />;
  const p = pair.data;

  return (
    <article className="report mx-auto max-w-3xl">
      <div className="no-print mb-6 flex items-center justify-between">
        <Link href={`/pairs/${p.id}`} className="text-sm underline underline-offset-2">
          ← Back to comparison
        </Link>
        <Button onClick={() => window.print()}>Print or save as PDF</Button>
      </div>

      <header className="flex items-start justify-between gap-6 border-b-2 border-ink pb-4">
        <div>
          <p className="flex items-center gap-2 text-sm font-semibold">
            <LogoMark size={20} /> Doppel · Similarity report
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight">
            <span className="num">{p.a.student_key}</span> and <span className="num">{p.b.student_key}</span>
          </h1>
        </div>
        <dl className="text-right text-sm">
          <dt className="sr-only">Generated</dt>
          <dd className="text-muted">Generated {dateTime(new Date().toISOString())}</dd>
          <dt className="sr-only">Pair</dt>
          <dd className="num text-muted">Pair #{p.id} · Batch #{p.batch_id}</dd>
        </dl>
      </header>

      <section className="mt-5 grid grid-cols-2 gap-x-8 gap-y-2 text-sm">
        <Fact label="Course" value={`${p.course_name} (${p.course_code})`} />
        <Fact label="Assignment" value={p.assignment_title} />
        <Fact label="Student A" value={<span className="num">{p.a.student_key} · {p.a.loc} lines</span>} />
        <Fact label="Student B" value={<span className="num">{p.b.student_key} · {p.b.loc} lines</span>} />
      </section>

      <Section title="Result">
        <div className="grid grid-cols-[1fr_16rem] gap-8">
          <div>
            <p className="text-sm">
              <strong>{p.flagged ? "Flagged" : "Not flagged"}</strong> for review. Reviewer decision: <ReviewChip status={p.review_status} />
            </p>
            {p.review_note && (
              <p className="mt-2 whitespace-pre-wrap rounded border border-rule p-3 text-sm">
                <span className="mb-1 block text-xs font-semibold uppercase tracking-wider text-muted">Reviewer note</span>
                {p.review_note}
              </p>
            )}
            <p className="mt-3 text-sm leading-relaxed">{p.explanation}</p>
          </div>
          <ScoreBars scores={p.scores} flagged={p.flagged} />
        </div>
      </Section>

      <Section title={`Matched blocks (${p.regions.length})`}>
        {p.regions.length === 0 ? (
          <p className="text-sm text-muted">No matching blocks were recorded for this pair.</p>
        ) : (
          <>
            <table className="w-full text-sm">
              <thead className="border-b border-rule text-left text-xs uppercase tracking-wider text-muted">
                <tr>
                  <th scope="col" className="py-1.5 pr-3 font-medium">#</th>
                  <th scope="col" className="py-1.5 pr-3 font-medium">{p.a.student_key}</th>
                  <th scope="col" className="py-1.5 pr-3 font-medium">{p.b.student_key}</th>
                  <th scope="col" className="py-1.5 font-medium">Found by</th>
                </tr>
              </thead>
              <tbody>
                {p.regions.map((r, i) => (
                  <tr key={i} className="border-b border-rule">
                    <td className="num py-1.5 pr-3">{i + 1}</td>
                    <td className="num py-1.5 pr-3">{r.file_a}:{lineRange(r.lines_a)}</td>
                    <td className="num py-1.5 pr-3">{r.file_b}:{lineRange(r.lines_b)}</td>
                    <td className="py-1.5">{detectorLabel(r.detector)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-6 space-y-5">
              {p.regions.map((r, i) => (
                <Block key={i} n={i + 1} region={r} pair={p} />
              ))}
            </div>
          </>
        )}
      </Section>

      <footer className="mt-8 border-t border-rule pt-3 text-xs text-muted">
        Similarity is evidence for a conversation, not proof of misconduct. Short or textbook solutions can legitimately match. All
        analysis ran on the institution&apos;s own server.
      </footer>
    </article>
  );
}

function Fact({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wider text-muted">{label}</dt>
      <dd className="font-medium">{value}</dd>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-7">
      <h2 className="mb-3 border-b border-rule pb-1 text-sm font-semibold uppercase tracking-wider text-muted">{title}</h2>
      {children}
    </section>
  );
}

function Block({ n, region, pair }: { n: number; region: Region; pair: PairDetail }) {
  return (
    <figure className="block-keep">
      <figcaption className="mb-1.5 text-sm font-medium">Block {n}</figcaption>
      <div className="grid grid-cols-2 gap-3">
        <Code submission={pair.a} path={region.file_a} lines={region.lines_a} />
        <Code submission={pair.b} path={region.file_b} lines={region.lines_b} />
      </div>
    </figure>
  );
}

function Code({ submission, path, lines }: { submission: Submission; path: string; lines: [number, number] }) {
  const { lines: shown, hidden } = excerpt(submission.files, path, lines);
  return (
    <div className="min-w-0 rounded border border-rule">
      <p className="num border-b border-rule bg-wash px-2 py-1 text-xs">
        {submission.student_key} · {path}:{lineRange(lines)}
      </p>
      <pre className="num marker overflow-hidden whitespace-pre-wrap break-all px-2 py-1.5 text-[10px] leading-4">
        {shown.map((l) => (
          <span key={l.n} className="block">
            <span className="mr-2 inline-block w-6 select-none text-right text-muted">{l.n}</span>
            {l.text || " "}
          </span>
        ))}
        {hidden > 0 && <span className="block text-muted">… {hidden} more matched lines not shown</span>}
      </pre>
    </div>
  );
}
