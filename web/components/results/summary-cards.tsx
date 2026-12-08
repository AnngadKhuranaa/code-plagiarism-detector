import { count, percent } from "@/lib/format";
import type { BatchStats } from "@/lib/types";
import { Card } from "../ui";

function Stat({ label, children, note }: { label: string; children: React.ReactNode; note?: React.ReactNode }) {
  return (
    <Card className="p-4">
      <p className="text-xs font-medium uppercase tracking-wider text-muted">{label}</p>
      <p className="num mt-1 text-3xl font-semibold tracking-tight">{children}</p>
      {note && <p className="mt-1 text-xs text-muted">{note}</p>}
    </Card>
  );
}

export function SummaryCards({ stats }: { stats: BatchStats }) {
  const pairs = stats.pairs;
  const share = pairs && pairs.possible > 0 ? pairs.checked / pairs.possible : null;
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <Stat label="Submissions" note="parsed and compared">
        {count(stats.submissions)}
      </Stat>

      <Card className="p-4">
        <p className="text-xs font-medium uppercase tracking-wider text-muted">Pairs checked vs n²</p>
        {pairs ? (
          <>
            <p className="num mt-1 text-3xl font-semibold tracking-tight">
              {count(pairs.checked)}
              <span className="text-lg font-normal text-muted"> / {count(pairs.possible)}</span>
            </p>
            <div
              className="mt-2 h-1.5 overflow-hidden rounded-full bg-wash"
              role="img"
              aria-label={`${percent(share)} of all possible pairs were compared`}
            >
              <div className="h-full bg-ink" style={{ width: `${Math.max((share ?? 0) * 100, share ? 1.5 : 0)}%` }} />
            </div>
            <p className="num mt-1.5 text-xs text-muted">
              {count(pairs.skipped)} skipped as dissimilar ({percent(share)} compared)
            </p>
          </>
        ) : (
          <p className="mt-1 text-sm text-muted">Not available</p>
        )}
      </Card>

      <Stat
        label="Flagged pairs"
        note={
          <>
            <span className="num">{stats.review.CONFIRMED}</span> confirmed · <span className="num">{stats.review.CLEARED}</span> cleared ·{" "}
            <span className="num">{stats.review.UNREVIEWED}</span> unreviewed
          </>
        }
      >
        {count(stats.flagged)}
      </Stat>

      <Stat label="Clusters" note="groups of students who share code">
        {count(stats.clusters)}
      </Stat>
    </div>
  );
}
