"use client";

import { useEffect, useRef } from "react";
import { Card } from "./ui";
import { Stepper } from "./stepper";
import type { BatchDetail } from "@/lib/types";
import { useBatchProgress } from "@/lib/use-batch-progress";

/**
 * Live pipeline view. Seeds from the fetched batch, then follows the SSE stream;
 * `onFinished` fires once when the server reports DONE or FAILED so the page can
 * refetch the full batch (stats, pairs) without a manual reload.
 */
export function BatchProgress({ batch, onFinished }: { batch: BatchDetail; onFinished: () => void }) {
  const { progress, connection, lastStage } = useBatchProgress(batch.id, true);
  const live = progress ?? batch;
  const finished = live.status === "DONE" || live.status === "FAILED";

  const notified = useRef(false);
  useEffect(() => {
    if (finished && !notified.current) {
      notified.current = true;
      onFinished();
    }
  }, [finished, onFinished]);

  const failed = live.status === "FAILED";
  return (
    <Card className="p-6">
      <Stepper current={live.status} failedAt={lastStage} />
      <div className="mt-6">
        <div className="mb-1.5 flex items-baseline justify-between text-sm">
          <span role="status" aria-live="polite">
            {failed ? "Analysis failed" : live.stage_message ?? "Waiting for a worker"}
          </span>
          <span className="num font-medium">{live.progress}%</span>
        </div>
        <div
          role="progressbar"
          aria-label="Batch progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={live.progress}
          className="h-2 overflow-hidden rounded-full bg-wash"
        >
          <div className={`h-full transition-[width] ${failed ? "bg-confirmed" : "bg-ink"}`} style={{ width: `${live.progress}%` }} />
        </div>
        {failed && live.error && (
          <p role="alert" className="num mt-4 whitespace-pre-wrap rounded-md border border-confirmed/40 bg-confirmed-wash p-3 text-xs text-confirmed">
            {live.error}
          </p>
        )}
        {connection === "reconnecting" && !finished && (
          <p className="mt-3 text-xs text-muted">Connection lost — reconnecting. The analysis keeps running on the server.</p>
        )}
      </div>
    </Card>
  );
}
