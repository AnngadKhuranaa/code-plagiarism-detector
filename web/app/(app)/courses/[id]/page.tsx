"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { Breadcrumbs } from "@/components/app-shell";
import { StarterCodeEditor } from "@/components/starter-code-editor";
import { Button, Card, Empty, ErrorNote, ErrorState, Field, Input, Loading, PageHeader, SectionTitle, Select, Tag } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { LANGUAGE_LABEL } from "@/lib/format";
import type { Language } from "@/lib/types";
import { useQuery } from "@/lib/use-query";

export default function CoursePage() {
  const id = Number(useParams<{ id: string }>().id);
  const router = useRouter();
  const course = useQuery(`course:${id}`, () => api.courses.get(id));
  const [starter, setStarter] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function create(e: React.SyntheticEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const threshold = String(data.get("threshold")).trim();
    setBusy(true);
    setError("");
    try {
      const created = await api.courses.createAssignment(id, {
        title: String(data.get("title")),
        language: data.get("language") as Language,
        starter_code: starter.trim() ? starter : null,
        thresholds: threshold ? { flag_threshold: Number(threshold) / 100 } : null,
      });
      router.push(`/assignments/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create the assignment.");
      setBusy(false);
    }
  }

  if (course.error) return <ErrorState error={course.error} onRetry={course.reload} />;
  if (!course.data) return <Loading />;

  return (
    <>
      <PageHeader
        eyebrow={<Breadcrumbs trail={[{ label: "Courses", href: "/" }, { label: course.data.code }]} />}
        title={course.data.name}
      />
      <div className="grid gap-8 lg:grid-cols-[1fr_26rem]">
        <section>
          <SectionTitle>Assignments</SectionTitle>
          {course.data.assignments.length === 0 && <Empty>No assignments yet. Create one to start uploading submissions.</Empty>}
          <ul className="space-y-2">
            {course.data.assignments.map((a) => (
              <li key={a.id}>
                <Link
                  href={`/assignments/${a.id}`}
                  className="flex items-center justify-between gap-4 rounded-lg border border-rule bg-sheet px-4 py-3 hover:border-ink/40"
                >
                  <span className="font-medium">{a.title}</span>
                  <Tag>{LANGUAGE_LABEL[a.language]}</Tag>
                </Link>
              </li>
            ))}
          </ul>
        </section>
        <Card className="h-fit p-5">
          <SectionTitle>New assignment</SectionTitle>
          <form onSubmit={create} className="space-y-4">
            <Field label="Title" htmlFor="title">
              <Input id="title" name="title" required maxLength={200} placeholder="Lab 3: Linked lists" />
            </Field>
            <Field label="Language" htmlFor="language">
              <Select id="language" name="language" defaultValue="PYTHON">
                <option value="PYTHON">Python</option>
                <option value="CPP">C++</option>
              </Select>
            </Field>
            <Field
              label="Starter code"
              htmlFor="starter-code"
              hint="Code you handed out. Matches against it are ignored so shared boilerplate is not flagged."
            >
              <StarterCodeEditor value={starter} onChange={setStarter} />
            </Field>
            <Field
              label="Flag threshold (%)"
              htmlFor="threshold"
              hint="Optional. Leave blank to use the default."
            >
              <Input id="threshold" name="threshold" type="number" min={0} max={100} step={1} className="num" />
            </Field>
            <ErrorNote>{error}</ErrorNote>
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? "Creating…" : "Create assignment"}
            </Button>
          </form>
        </Card>
      </div>
    </>
  );
}
