"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Breadcrumbs } from "@/components/app-shell";
import { BatchChip } from "@/components/status-chip";
import { StarterCodeEditor } from "@/components/starter-code-editor";
import { Button, ButtonLink, Card, Empty, ErrorNote, ErrorState, Field, Input, Loading, PageHeader, SectionTitle, Tag } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { dateTime, LANGUAGE_LABEL } from "@/lib/format";
import type { Assignment } from "@/lib/types";
import { useQuery } from "@/lib/use-query";

export default function AssignmentPage() {
  const id = Number(useParams<{ id: string }>().id);
  const assignment = useQuery(`assignment:${id}`, () => api.assignments.get(id));
  const batches = useQuery(`assignment-batches:${id}`, () => api.assignments.batches(id));
  const course = useQuery(
    assignment.data ? `course:${assignment.data.course_id}` : null,
    () => api.courses.get(assignment.data!.course_id),
  );

  if (assignment.error) return <ErrorState error={assignment.error} onRetry={assignment.reload} />;
  if (!assignment.data) return <Loading />;
  const a = assignment.data;

  return (
    <>
      <PageHeader
        eyebrow={
          <Breadcrumbs
            trail={[
              { label: "Courses", href: "/" },
              { label: course.data?.code ?? "Course", href: `/courses/${a.course_id}` },
              { label: a.title },
            ]}
          />
        }
        title={
          <span className="flex items-center gap-3">
            {a.title} <Tag>{LANGUAGE_LABEL[a.language]}</Tag>
          </span>
        }
        actions={<ButtonLink href={`/assignments/${id}/upload`}>New batch</ButtonLink>}
      />
      <div className="grid gap-8 lg:grid-cols-[1fr_26rem]">
        <section>
          <SectionTitle>Batches</SectionTitle>
          {batches.error && <ErrorNote>{batches.error.message}</ErrorNote>}
          {batches.loading && <Loading />}
          {batches.data?.length === 0 && <Empty>No batches yet. Upload a zip of student submissions.</Empty>}
          {!!batches.data?.length && (
            <Card className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="border-b border-rule text-left text-xs uppercase tracking-wider text-muted">
                  <tr>
                    <th scope="col" className="px-4 py-2 font-medium">Batch</th>
                    <th scope="col" className="px-4 py-2 font-medium">Uploaded</th>
                    <th scope="col" className="px-4 py-2 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {batches.data.map((b) => (
                    <tr key={b.id} className="border-b border-rule last:border-0">
                      <td className="px-4 py-2.5">
                        <Link href={`/batches/${b.id}`} className="num font-medium underline underline-offset-2">
                          #{b.id}
                        </Link>
                      </td>
                      <td className="px-4 py-2.5 text-muted">{dateTime(b.created_at)}</td>
                      <td className="px-4 py-2.5">
                        <span className="inline-flex items-center gap-2">
                          <BatchChip status={b.status} />
                          {b.status !== "DONE" && b.status !== "FAILED" && <span className="num text-xs text-muted">{b.progress}%</span>}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </section>
        <AssignmentSettings key={a.id} assignment={a} onSaved={assignment.reload} />
      </div>
    </>
  );
}

function AssignmentSettings({ assignment, onSaved }: { assignment: Assignment; onSaved: () => void }) {
  const [title, setTitle] = useState(assignment.title);
  const [starter, setStarter] = useState(assignment.starter_code ?? "");
  const [threshold, setThreshold] = useState(
    assignment.thresholds?.flag_threshold == null ? "" : String(Math.round(assignment.thresholds.flag_threshold * 100)),
  );
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  async function save(e: React.SyntheticEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      await api.assignments.patch(assignment.id, {
        title,
        starter_code: starter.trim() ? starter : null,
        thresholds: threshold.trim() ? { flag_threshold: Number(threshold) / 100 } : null,
      });
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="h-fit p-5">
      <SectionTitle>Settings</SectionTitle>
      <form onSubmit={save} className="space-y-4">
        <Field label="Title" htmlFor="title">
          <Input id="title" value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} />
        </Field>
        <Field
          label="Starter code"
          htmlFor="starter-code"
          hint="Applies to batches processed after you save."
        >
          <StarterCodeEditor value={starter} onChange={setStarter} />
        </Field>
        <Field label="Flag threshold (%)" htmlFor="threshold" hint="Blank uses the default.">
          <Input
            id="threshold"
            type="number"
            min={0}
            max={100}
            step={1}
            value={threshold}
            onChange={(e) => setThreshold(e.target.value)}
            className="num"
          />
        </Field>
        <ErrorNote>{error}</ErrorNote>
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={busy}>
            {busy ? "Saving…" : "Save changes"}
          </Button>
          {saved && <span role="status" className="text-sm text-cleared">Saved</span>}
        </div>
      </form>
    </Card>
  );
}
