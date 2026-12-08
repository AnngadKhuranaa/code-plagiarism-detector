import type { BatchStatus, ReviewStatus } from "@/lib/types";

const REVIEW: Record<ReviewStatus, { label: string; tone: string; glyph: string }> = {
  UNREVIEWED: { label: "Unreviewed", tone: "border-rule bg-sheet text-muted", glyph: "M5 2.2a2.8 2.8 0 100 5.6 2.8 2.8 0 000-5.6z" },
  CONFIRMED: { label: "Confirmed", tone: "border-confirmed/40 bg-confirmed-wash text-confirmed", glyph: "M2 2l6 6M8 2L2 8" },
  CLEARED: { label: "Cleared", tone: "border-cleared/40 bg-cleared-wash text-cleared", glyph: "M1.8 5.2l2.3 2.3 4.2-4.8" },
};

/** Review state: colour + icon + the word. */
export function ReviewChip({ status }: { status: ReviewStatus }) {
  const { label, tone, glyph } = REVIEW[status];
  return (
    <Chip tone={tone}>
      <svg width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d={glyph} />
      </svg>
      {label}
    </Chip>
  );
}

const BATCH: Record<BatchStatus, { label: string; tone: string }> = {
  QUEUED: { label: "Queued", tone: "border-rule bg-sheet text-muted" },
  EXTRACTING: { label: "Extracting", tone: "border-ink/30 bg-wash text-ink" },
  PARSING: { label: "Parsing", tone: "border-ink/30 bg-wash text-ink" },
  FINGERPRINTING: { label: "Fingerprinting", tone: "border-ink/30 bg-wash text-ink" },
  EMBEDDING: { label: "Embedding", tone: "border-ink/30 bg-wash text-ink" },
  COMPARING: { label: "Comparing", tone: "border-ink/30 bg-wash text-ink" },
  CLUSTERING: { label: "Clustering", tone: "border-ink/30 bg-wash text-ink" },
  DONE: { label: "Done", tone: "border-cleared/40 bg-cleared-wash text-cleared" },
  FAILED: { label: "Failed", tone: "border-confirmed/40 bg-confirmed-wash text-confirmed" },
};

export function BatchChip({ status }: { status: BatchStatus }) {
  const { label, tone } = BATCH[status];
  return <Chip tone={tone}>{label}</Chip>;
}

function Chip({ tone, children }: { tone: string; children: React.ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium ${tone}`}>
      {children}
    </span>
  );
}
