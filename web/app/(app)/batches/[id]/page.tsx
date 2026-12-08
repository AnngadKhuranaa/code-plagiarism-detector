"use client";

import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { Breadcrumbs } from "@/components/app-shell";
import { BatchProgress } from "@/components/batch-progress";
import { Overview } from "@/components/results/overview";
import { BatchChip } from "@/components/status-chip";
import { Button, ButtonAnchor, ErrorNote, ErrorState, Loading, PageHeader } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useQuery } from "@/lib/use-query";

export default function BatchPage() {
  const id = Number(useParams<{ id: string }>().id);
  const router = useRouter();
  const batch = useQuery(`batch:${id}`, () => api.batches.get(id));
  const assignment = useQuery(
    batch.data ? `assignment:${batch.data.assignment_id}` : null,
    () => api.assignments.get(batch.data!.assignment_id),
  );
  const [deleteError, setDeleteError] = useState("");

  async function remove() {
    if (!window.confirm("Delete this batch? The uploaded code and all results are removed permanently.")) return;
    try {
      await api.batches.remove(id);
      router.replace(batch.data ? `/assignments/${batch.data.assignment_id}` : "/");
    } catch (err) {
      setDeleteError(err instanceof ApiError ? err.message : "Could not delete the batch.");
    }
  }

  if (batch.error) return <ErrorState error={batch.error} onRetry={batch.reload} />;
  if (!batch.data) return <Loading />;
  const b = batch.data;
  const done = b.status === "DONE";

  return (
    <>
      <PageHeader
        eyebrow={
          <Breadcrumbs
            trail={[
              { label: "Courses", href: "/" },
              {
                label: assignment.data?.title ?? "Assignment",
                href: `/assignments/${b.assignment_id}`,
              },
              { label: `Batch #${b.id}` },
            ]}
          />
        }
        title={
          <span className="flex items-center gap-3">
            Batch <span className="num">#{b.id}</span> <BatchChip status={b.status} />
          </span>
        }
        actions={
          <>
            {done && (
              <ButtonAnchor href={api.batches.exportUrl(b.id)} download>
                Export CSV
              </ButtonAnchor>
            )}
            <Button variant="danger" onClick={remove}>
              Delete batch
            </Button>
          </>
        }
      />
      <p className="-mt-3 mb-6 text-sm text-muted">Uploaded {dateTime(b.created_at)}</p>
      <ErrorNote>{deleteError}</ErrorNote>
      {done ? <Overview batch={b} /> : <BatchProgress batch={b} onFinished={batch.reload} />}
    </>
  );
}
