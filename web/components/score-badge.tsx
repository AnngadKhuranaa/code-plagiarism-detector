import { percent } from "@/lib/format";

/**
 * A similarity score. The number is always printed; "flagged" is spelled out as a
 * word and a mark as well as amber, so meaning never depends on colour alone.
 */
export function ScoreBadge({
  score,
  flagged = false,
  size = "md",
}: {
  score: number | null;
  flagged?: boolean;
  size?: "sm" | "md" | "lg";
}) {
  const sizing = { sm: "text-xs px-1.5 py-0.5", md: "text-sm px-2 py-0.5", lg: "text-lg px-3 py-1" }[size];
  const tone = flagged
    ? "border-amber bg-amber-wash text-amber-ink"
    : "border-rule bg-sheet text-ink";
  return (
    <span
      className={`num inline-flex items-center gap-1.5 whitespace-nowrap rounded border font-medium ${sizing} ${tone}`}
    >
      {flagged && (
        <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
          <path d="M1 9V1.5h7L6.2 4.2 8 6.9H2.3V9z" fill="currentColor" />
        </svg>
      )}
      {percent(score)}
      {flagged && <span className="font-sans text-[0.7em] font-semibold uppercase tracking-wide">Flagged</span>}
    </span>
  );
}

/** A plain labelled score for per-detector columns (never flagged on its own). */
export function ScoreText({ score }: { score: number | null }) {
  return <span className="num">{percent(score)}</span>;
}
