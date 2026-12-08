import type { BatchStatus } from "@/lib/types";

export const STAGES: { status: BatchStatus; label: string }[] = [
  { status: "EXTRACTING", label: "Extract" },
  { status: "PARSING", label: "Parse" },
  { status: "FINGERPRINTING", label: "Fingerprint" },
  { status: "EMBEDDING", label: "Embed" },
  { status: "COMPARING", label: "Compare" },
  { status: "CLUSTERING", label: "Cluster" },
];

type StepState = "done" | "active" | "pending" | "failed";

/**
 * `current` is the batch status; for FAILED pass the last stage seen as `failedAt`
 * so the broken step can be marked. Each step carries its state as text, not colour.
 */
export function Stepper({ current, failedAt }: { current: BatchStatus; failedAt: BatchStatus | null }) {
  const reference = current === "FAILED" ? failedAt : current;
  const index = current === "DONE" ? STAGES.length : STAGES.findIndex((s) => s.status === reference);
  return (
    <ol className="grid grid-cols-2 gap-3 sm:grid-cols-6" aria-label="Analysis stages">
      {STAGES.map((stage, i) => {
        const state: StepState =
          i < index ? "done" : i === index ? (current === "FAILED" ? "failed" : current === "DONE" ? "done" : "active") : "pending";
        return <Step key={stage.status} n={i + 1} label={stage.label} state={state} />;
      })}
    </ol>
  );
}

const STATE_TEXT: Record<StepState, string> = { done: "Done", active: "In progress", pending: "Waiting", failed: "Failed" };

function Step({ n, label, state }: { n: number; label: string; state: StepState }) {
  const ring = {
    done: "border-cleared bg-cleared text-white",
    active: "border-ink bg-highlight/60 text-ink",
    pending: "border-rule bg-sheet text-muted",
    failed: "border-confirmed bg-confirmed text-white",
  }[state];
  return (
    <li aria-current={state === "active" ? "step" : undefined} className="flex items-center gap-3 sm:flex-col sm:items-start">
      <span className={`num flex h-8 w-8 shrink-0 items-center justify-center rounded-full border text-sm font-medium ${ring}`}>
        {state === "done" ? (
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M2.5 7.5l3 3 6-7" />
          </svg>
        ) : state === "failed" ? (
          "!"
        ) : (
          n
        )}
      </span>
      <span>
        <span className="block text-sm font-medium">{label}</span>
        <span className="block text-xs text-muted">{STATE_TEXT[state]}</span>
      </span>
    </li>
  );
}
