"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";
import { count } from "@/lib/format";
import type { PairQuery, ReviewStatus, SortKey } from "@/lib/types";
import { useQuery } from "@/lib/use-query";
import { ScoreBadge, ScoreText } from "../score-badge";
import { ReviewChip } from "../status-chip";
import { Button, Card, Empty, ErrorNote, Input, Loading, Select } from "../ui";

const PAGE = 25;

const COLUMNS = [
  { field: "final_score", label: "Final" },
  { field: "winnow_score", label: "Tokens" },
  { field: "ast_score", label: "Structure" },
  { field: "embed_score", label: "Semantic" },
] as const;

export function PairsTable({ batchId }: { batchId: number }) {
  const [flaggedOnly, setFlaggedOnly] = useState(true);
  const [minScore, setMinScore] = useState("");
  const [review, setReview] = useState<ReviewStatus | "">("");
  const [student, setStudent] = useState("");
  const [sort, setSort] = useState<SortKey>("-final_score");
  const [offset, setOffset] = useState(0);

  const min = minScore.trim() === "" ? undefined : Math.min(Math.max(Number(minScore), 0), 100) / 100;
  const params: PairQuery = {
    flagged: flaggedOnly ? true : undefined,
    min_score: Number.isNaN(min) ? undefined : min,
    review_status: review || undefined,
    student: student.trim() || undefined,
    sort,
    limit: PAGE,
    offset,
  };
  const page = useQuery(`pairs:${batchId}:${JSON.stringify(params)}`, () => api.batches.pairs(batchId, params));

  // Any filter change returns to the first page.
  const filter = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setOffset(0);
  };

  function toggleSort(field: (typeof COLUMNS)[number]["field"]) {
    setSort(sort === `-${field}` ? field : `-${field}`);
    setOffset(0);
  }

  const total = page.data?.total ?? 0;
  return (
    <div>
      <form
        onSubmit={(e) => e.preventDefault()}
        className="mb-3 flex flex-wrap items-end gap-x-5 gap-y-3"
        aria-label="Filter pairs"
      >
        <label className="flex items-center gap-2 pb-2 text-sm">
          <input type="checkbox" checked={flaggedOnly} onChange={(e) => filter(setFlaggedOnly)(e.target.checked)} className="h-4 w-4 accent-ink" />
          Flagged only
        </label>
        <div className="w-28">
          <label htmlFor="min-score" className="mb-1 block text-xs text-muted">Min score (%)</label>
          <Input id="min-score" type="number" min={0} max={100} value={minScore} onChange={(e) => filter(setMinScore)(e.target.value)} className="num" />
        </div>
        <div className="w-40">
          <label htmlFor="review" className="mb-1 block text-xs text-muted">Review</label>
          <Select id="review" value={review} onChange={(e) => filter(setReview)(e.target.value as ReviewStatus | "")}>
            <option value="">Any</option>
            <option value="UNREVIEWED">Unreviewed</option>
            <option value="CONFIRMED">Confirmed</option>
            <option value="CLEARED">Cleared</option>
          </Select>
        </div>
        <div className="w-56">
          <label htmlFor="student" className="mb-1 block text-xs text-muted">Student</label>
          <Input id="student" type="search" value={student} onChange={(e) => filter(setStudent)(e.target.value)} placeholder="Name or ID" />
        </div>
      </form>

      {page.error && <ErrorNote>{page.error.message}</ErrorNote>}
      {!page.data && !page.error && <Loading />}
      {page.data && page.data.items.length === 0 && <Empty>No pairs match these filters.</Empty>}
      {page.data && page.data.items.length > 0 && (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <caption className="sr-only">Pairs of submissions ranked by similarity</caption>
            <thead className="border-b border-rule text-left text-xs uppercase tracking-wider text-muted">
              <tr>
                <th scope="col" className="px-4 py-2 font-medium">Students</th>
                {COLUMNS.map((c) => {
                  const active = sort === c.field || sort === `-${c.field}`;
                  return (
                    <th key={c.field} scope="col" aria-sort={active ? (sort.startsWith("-") ? "descending" : "ascending") : "none"} className="px-3 py-2 font-medium">
                      <button type="button" onClick={() => toggleSort(c.field)} className="inline-flex items-center gap-1 uppercase tracking-wider hover:text-ink">
                        {c.label}
                        <span aria-hidden="true" className={active ? "text-ink" : "text-rule"}>
                          {active && !sort.startsWith("-") ? "▲" : "▼"}
                        </span>
                      </button>
                    </th>
                  );
                })}
                <th scope="col" className="px-3 py-2 font-medium">Review</th>
              </tr>
            </thead>
            <tbody>
              {page.data.items.map((p) => (
                <tr key={p.id} className="border-b border-rule last:border-0 hover:bg-wash/60">
                  <td className="px-4 py-2.5">
                    <Link href={`/pairs/${p.id}`} className="font-medium underline decoration-rule underline-offset-2 hover:decoration-ink">
                      <span className="num">{p.student_a}</span> <span aria-hidden="true">↔</span>
                      <span className="sr-only">and</span> <span className="num">{p.student_b}</span>
                    </Link>
                  </td>
                  <td className="px-3 py-2.5">
                    <ScoreBadge score={p.scores.final} flagged={p.flagged} size="sm" />
                  </td>
                  <td className="px-3 py-2.5"><ScoreText score={p.scores.winnow} /></td>
                  <td className="px-3 py-2.5"><ScoreText score={p.scores.ast} /></td>
                  <td className="px-3 py-2.5"><ScoreText score={p.scores.embed} /></td>
                  <td className="px-3 py-2.5"><ReviewChip status={p.review_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {total > 0 && (
        <div className="mt-3 flex items-center justify-between text-sm text-muted">
          <span className="num" role="status">
            {count(offset + 1)}–{count(Math.min(offset + PAGE, total))} of {count(total)}
          </span>
          <span className="flex gap-2">
            <Button variant="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
              Previous
            </Button>
            <Button variant="secondary" disabled={offset + PAGE >= total} onClick={() => setOffset(offset + PAGE)}>
              Next
            </Button>
          </span>
        </div>
      )}
    </div>
  );
}
