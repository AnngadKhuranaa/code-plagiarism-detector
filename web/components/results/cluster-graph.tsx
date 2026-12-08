"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { layoutCluster } from "@/lib/graph";
import { percent } from "@/lib/format";
import type { Cluster } from "@/lib/types";
import { ScoreBadge } from "../score-badge";
import { Button, Card, Empty } from "../ui";

const W = 340;
const H = 230;
const SHOWN = 6;

/** Each cluster is its own small graph: nodes are students, edges are flagged pairs. */
export function ClusterGraph({ batchId, clusters }: { batchId: number; clusters: Cluster[] }) {
  const [all, setAll] = useState(false);
  if (clusters.length === 0) return <Empty>No copy clusters: no flagged pairs link students together.</Empty>;
  const ordered = [...clusters].sort((a, b) => b.max_score - a.max_score);
  const visible = all ? ordered : ordered.slice(0, SHOWN);
  return (
    <div>
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {visible.map((c, i) => (
          <li key={c.id}>
            <ClusterCard batchId={batchId} cluster={c} rank={i + 1} />
          </li>
        ))}
      </ul>
      {clusters.length > SHOWN && (
        <div className="mt-4 text-center">
          <Button variant="secondary" onClick={() => setAll(!all)}>
            {all ? "Show fewer" : `Show all ${clusters.length} clusters`}
          </Button>
        </div>
      )}
    </div>
  );
}

function ClusterCard({ batchId, cluster, rank }: { batchId: number; cluster: Cluster; rank: number }) {
  const layout = useMemo(
    () => layoutCluster(cluster.members.map((m) => m.id), cluster.edges, W / 2 - 60, H / 2 - 28),
    [cluster],
  );
  const name = new Map(cluster.members.map((m) => [m.id, m.student_key]));
  const labelEdges = cluster.edges.length <= 8;

  return (
    <Card className="p-4">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-sm font-medium">
          Cluster {rank} <span className="num font-normal text-muted">· {cluster.size} students</span>
        </h3>
        <ScoreBadge score={cluster.max_score} flagged size="sm" />
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`Cluster of ${cluster.size} students: ${cluster.members.map((m) => m.student_key).join(", ")}`}>
        <g transform={`translate(${W / 2} ${H / 2})`}>
          {cluster.edges.map((e) => {
            const a = layout.get(e.a);
            const b = layout.get(e.b);
            if (!a || !b) return null;
            const score = e.score ?? 0;
            return (
              <g key={e.pair_id}>
                <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="var(--color-amber)" strokeWidth={1 + score * 3} strokeOpacity={0.75} strokeLinecap="round">
                  <title>{`${name.get(e.a)} ↔ ${name.get(e.b)}: ${percent(e.score)}`}</title>
                </line>
                {labelEdges && (
                  <text x={(a.x + b.x) / 2} y={(a.y + b.y) / 2 - 4} textAnchor="middle" className="num" fontSize="9" fill="var(--color-amber-ink)" stroke="var(--color-sheet)" strokeWidth="3" paintOrder="stroke">
                    {percent(e.score)}
                  </text>
                )}
              </g>
            );
          })}
          {cluster.members.map((m) => {
            const p = layout.get(m.id)!;
            return (
              <g key={m.id} transform={`translate(${p.x} ${p.y})`}>
                <circle r="6" fill="var(--color-sheet)" stroke="var(--color-ink)" strokeWidth="2" />
                <text y="19" textAnchor="middle" className="num" fontSize="10" fill="var(--color-ink)" stroke="var(--color-sheet)" strokeWidth="3" paintOrder="stroke">
                  {m.student_key.length > 16 ? `${m.student_key.slice(0, 15)}…` : m.student_key}
                </text>
              </g>
            );
          })}
        </g>
      </svg>
      <ul className="num mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs">
        {cluster.members.map((m) => (
          <li key={m.id}>
            <Link href={`/batches/${batchId}/students/${encodeURIComponent(m.student_key)}`} className="underline decoration-rule underline-offset-2 hover:decoration-ink">
              {m.student_key}
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}
