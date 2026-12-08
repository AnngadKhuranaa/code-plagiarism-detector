import { percent } from "@/lib/format";
import type { PairScores } from "@/lib/types";

const ROWS: { key: keyof PairScores; label: string; hint: string }[] = [
  { key: "final", label: "Final", hint: "Fused score used for flagging" },
  { key: "winnow", label: "Tokens", hint: "Shared token fingerprints after renaming" },
  { key: "ast", label: "Structure", hint: "Matching code structure (AST subtrees)" },
  { key: "embed", label: "Semantic", hint: "Embedding similarity of the whole code" },
];

/** One bar per detector. The value is always printed; the bar is only a visual aid. */
export function ScoreBars({ scores, flagged }: { scores: PairScores; flagged: boolean }) {
  return (
    <dl className="space-y-3">
      {ROWS.map(({ key, label, hint }) => {
        const value = scores[key];
        const isFinal = key === "final";
        return (
          <div key={key}>
            <div className="flex items-baseline justify-between text-sm">
              <dt className={isFinal ? "font-semibold" : ""} title={hint}>
                {label}
                {isFinal && flagged && <span className="ml-2 text-xs font-semibold uppercase tracking-wide text-amber-ink">Flagged</span>}
              </dt>
              <dd className="num font-medium">{value === null ? "not computed" : percent(value)}</dd>
            </div>
            <div
              role="meter"
              aria-label={`${label} score`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={value === null ? undefined : Math.round(value * 100)}
              aria-valuetext={percent(value)}
              className="mt-1 h-2 overflow-hidden rounded-full bg-wash"
            >
              {value !== null && (
                <div
                  className={`h-full rounded-full ${isFinal && flagged ? "bg-amber" : isFinal ? "bg-ink" : "bg-ink/55"}`}
                  style={{ width: `${Math.max(value * 100, value > 0 ? 1 : 0)}%` }}
                />
              )}
            </div>
          </div>
        );
      })}
    </dl>
  );
}
