"use client";

import { useEffect, useState } from "react";
import { api } from "./api";
import type { BatchStatus, ProgressEvent } from "./types";

const RUNNING: BatchStatus[] = ["EXTRACTING", "PARSING", "FINGERPRINTING", "EMBEDDING", "COMPARING", "CLUSTERING"];

export type Connection = "connecting" | "live" | "reconnecting" | "closed";

/**
 * Live batch progress over Server-Sent Events. EventSource reconnects by itself;
 * the server sends "end" once the batch is DONE or FAILED, which closes the stream.
 * `enabled` false keeps the stream closed (finished batches need none).
 */
export function useBatchProgress(batchId: number, enabled: boolean) {
  const [progress, setProgress] = useState<ProgressEvent | null>(null);
  const [connection, setConnection] = useState<Connection>("connecting");
  // Last pipeline stage seen, so a FAILED batch can show which step broke.
  const [lastStage, setLastStage] = useState<BatchStatus | null>(null);

  useEffect(() => {
    if (!enabled) return;
    const source = new EventSource(api.batches.eventsUrl(batchId));
    source.onopen = () => setConnection("live");
    source.addEventListener("progress", (e) => {
      setConnection("live");
      const event = JSON.parse((e as MessageEvent<string>).data) as ProgressEvent;
      setProgress(event);
      if (RUNNING.includes(event.status)) setLastStage(event.status);
    });
    source.addEventListener("end", () => {
      setConnection("closed");
      source.close();
    });
    // CLOSED means the server refused (401/404): do not spin forever.
    source.onerror = () => setConnection(source.readyState === EventSource.CLOSED ? "closed" : "reconnecting");
    return () => source.close();
  }, [batchId, enabled]);

  return { progress, connection, lastStage };
}
