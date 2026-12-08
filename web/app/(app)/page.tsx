"use client";

import Link from "next/link";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useQuery } from "@/lib/use-query";
import { Button, Card, Empty, ErrorNote, Field, Input, Loading, PageHeader, SectionTitle } from "@/components/ui";

export default function CoursesPage() {
  const courses = useQuery("courses", api.courses.list);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function create(e: React.SyntheticEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setError("");
    try {
      await api.courses.create({
        name: String(data.get("name")),
        code: String(data.get("code")),
        term: String(data.get("term")),
      });
      form.reset();
      courses.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create the course.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader title="Courses" />
      <div className="grid gap-8 md:grid-cols-[1fr_20rem]">
        <section>
          <SectionTitle>Your courses</SectionTitle>
          {courses.error && <ErrorNote>{courses.error.message}</ErrorNote>}
          {courses.loading && <Loading />}
          {courses.data?.length === 0 && <Empty>No courses yet. Create your first one.</Empty>}
          <ul className="space-y-2">
            {courses.data?.map((c) => (
              <li key={c.id}>
                <Link
                  href={`/courses/${c.id}`}
                  className="flex items-baseline justify-between gap-4 rounded-lg border border-rule bg-sheet px-4 py-3 hover:border-ink/40"
                >
                  <span className="font-medium">{c.name}</span>
                  <span className="num text-sm text-muted">
                    {c.code} · {c.term}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
        <Card className="h-fit p-5">
          <SectionTitle>New course</SectionTitle>
          <form onSubmit={create} className="space-y-4">
            <Field label="Name" htmlFor="name">
              <Input id="name" name="name" required maxLength={200} placeholder="Data Structures" />
            </Field>
            <Field label="Course code" htmlFor="code">
              <Input id="code" name="code" required maxLength={50} placeholder="CS201" />
            </Field>
            <Field label="Term" htmlFor="term">
              <Input id="term" name="term" required maxLength={50} placeholder="Autumn 2026" />
            </Field>
            <ErrorNote>{error}</ErrorNote>
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? "Creating…" : "Create course"}
            </Button>
          </form>
        </Card>
      </div>
    </>
  );
}
