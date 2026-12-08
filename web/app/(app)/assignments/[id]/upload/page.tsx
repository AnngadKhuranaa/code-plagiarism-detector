"use client";

import { useParams, useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Breadcrumbs } from "@/components/app-shell";
import { Button, Card, ErrorNote, ErrorState, Loading, PageHeader, SectionTitle } from "@/components/ui";
import { api, ApiError, uploadBatch } from "@/lib/api";
import { bytes } from "@/lib/format";
import { MAX_ZIP_BYTES } from "@/lib/limits";
import { useQuery } from "@/lib/use-query";

const STRUCTURE = `submissions.zip
├── alice_2041/          one folder per student
│   ├── main.cpp
│   └── utils.h
├── bob_2057/
│   └── main.cpp
└── carol_2063.cpp       or one file per student`;

function check(file: File): string {
  if (!file.name.toLowerCase().endsWith(".zip")) return "Choose a .zip file.";
  if (file.size > MAX_ZIP_BYTES) return `That zip is ${bytes(file.size)}; the limit is ${bytes(MAX_ZIP_BYTES)}.`;
  if (file.size === 0) return "That file is empty.";
  return "";
}

export default function UploadPage() {
  const id = Number(useParams<{ id: string }>().id);
  const router = useRouter();
  const assignment = useQuery(`assignment:${id}`, () => api.assignments.get(id));
  const input = useRef<HTMLInputElement>(null);
  const abort = useRef<AbortController | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [progress, setProgress] = useState<number | null>(null); // null = not uploading
  const uploading = progress !== null;

  function choose(f: File | undefined) {
    if (!f || uploading) return;
    const problem = check(f);
    setError(problem);
    setFile(problem ? null : f);
  }

  async function start() {
    if (!file) return;
    abort.current = new AbortController();
    setError("");
    setProgress(0);
    try {
      const batch = await uploadBatch(id, file, setProgress, abort.current.signal);
      router.push(`/batches/${batch.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
      setProgress(null);
    }
  }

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
              { label: a.title, href: `/assignments/${id}` },
              { label: "New batch" },
            ]}
          />
        }
        title="Upload submissions"
      />
      <div className="grid gap-8 lg:grid-cols-[1fr_22rem]">
        <section>
          <div
            onDragOver={(e) => {
              e.preventDefault();
              if (!uploading) setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              choose(e.dataTransfer.files[0]);
            }}
            className={`flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-14 text-center transition-colors ${
              dragging ? "marker border-amber" : "border-rule bg-sheet"
            }`}
          >
            <p className="text-base font-medium">{dragging ? "Drop the zip here" : "Drag a .zip of submissions here"}</p>
            <p className="mt-1 text-sm text-muted">or</p>
            <input
              ref={input}
              type="file"
              accept=".zip,application/zip"
              className="sr-only"
              aria-label="Choose zip file"
              onChange={(e) => {
                choose(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            <Button variant="secondary" className="mt-3" disabled={uploading} onClick={() => input.current?.click()}>
              Choose file
            </Button>
            <p className="mt-4 text-xs text-muted">Up to {bytes(MAX_ZIP_BYTES)}. Only {a.language === "CPP" ? "C++" : "Python"} files are read.</p>
          </div>

          {file && (
            <Card className="mt-4 p-4">
              <div className="flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <p className="truncate font-medium">{file.name}</p>
                  <p className="num text-xs text-muted">{bytes(file.size)}</p>
                </div>
                {!uploading && (
                  <Button variant="ghost" onClick={() => setFile(null)}>
                    Remove
                  </Button>
                )}
              </div>
              {uploading && (
                <div className="mt-3">
                  <div
                    role="progressbar"
                    aria-label="Upload progress"
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={Math.round(progress * 100)}
                    className="h-2 overflow-hidden rounded-full bg-wash"
                  >
                    <div className="h-full bg-ink transition-[width]" style={{ width: `${progress * 100}%` }} />
                  </div>
                  <p className="num mt-1.5 text-xs text-muted" role="status">
                    {progress < 1 ? `Uploading… ${Math.round(progress * 100)}%` : "Uploaded. Queuing for analysis…"}
                  </p>
                </div>
              )}
            </Card>
          )}

          <div className="mt-4 space-y-3">
            <ErrorNote>{error}</ErrorNote>
            <div className="flex gap-2">
              <Button onClick={start} disabled={!file || uploading}>
                {uploading ? "Uploading…" : "Upload and analyse"}
              </Button>
              {uploading && (
                <Button variant="secondary" onClick={() => abort.current?.abort()}>
                  Cancel
                </Button>
              )}
            </div>
          </div>
        </section>

        <aside>
          <SectionTitle>Expected structure</SectionTitle>
          <pre className="num overflow-x-auto rounded-lg border border-rule bg-sheet p-4 text-xs leading-5">{STRUCTURE}</pre>
          <p className="mt-3 text-sm text-muted">
            The folder or file name becomes the student key shown in results, so use roll numbers or IDs. Nothing leaves your
            server, and you can delete the batch and its code at any time.
          </p>
        </aside>
      </div>
    </>
  );
}
