"use client";

import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";
import type { BatchDetail } from "@/lib/types";
import { ErrorNote, ErrorState, Loading, SectionTitle } from "../ui";
import { ClusterGraph } from "./cluster-graph";
import { Histogram } from "./histogram";
import { PairsTable } from "./pairs-table";
import { SummaryCards } from "./summary-cards";

export function Overview({ batch }: { batch: BatchDetail }) {
  const stats = useQuery(`stats:${batch.id}`, () => api.batches.stats(batch.id));
  const clusters = useQuery(`clusters:${batch.id}`, () => api.batches.clusters(batch.id));

  if (stats.error) return <ErrorState error={stats.error} onRetry={stats.reload} />;
  if (!stats.data) return <Loading label="Loading results…" />;

  return (
    <div className="space-y-10">
      <SummaryCards stats={stats.data} />

      <section aria-labelledby="hist-title">
        <SectionTitle>
          <span id="hist-title">Score distribution</span>
        </SectionTitle>
        <Histogram bins={stats.data.histogram} />
      </section>

      <section aria-labelledby="pairs-title">
        <SectionTitle>
          <span id="pairs-title">Suspicious pairs</span>
        </SectionTitle>
        <PairsTable batchId={batch.id} />
      </section>

      <section aria-labelledby="clusters-title">
        <SectionTitle>
          <span id="clusters-title">Copy clusters</span>
        </SectionTitle>
        {clusters.error && <ErrorNote>{clusters.error.message}</ErrorNote>}
        {clusters.loading ? <Loading /> : <ClusterGraph batchId={batch.id} clusters={clusters.data ?? []} />}
      </section>

      {batch.skipped_files.length > 0 && (
        <details className="rounded-lg border border-rule bg-sheet px-4 py-3 text-sm">
          <summary className="cursor-pointer font-medium">
            <span className="num">{batch.skipped_files.length}</span> files were skipped
          </summary>
          <ul className="num mt-3 max-h-48 space-y-1 overflow-auto text-xs">
            {batch.skipped_files.map((f) => (
              <li key={f.path}>
                {f.path} <span className="text-muted">— {f.reason}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
