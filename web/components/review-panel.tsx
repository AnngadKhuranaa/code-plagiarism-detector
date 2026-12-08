"use client";

import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { ReviewStatus } from "@/lib/types";
import { ReviewChip } from "./status-chip";
import { Button, Card, ErrorNote, SectionTitle } from "./ui";

const NOTE_LIMIT = 5000; // mirrors max_review_note_chars

const CHOICES: { status: ReviewStatus; label: string; tone: string }[] = [
  { status: "CONFIRMED", label: "Confirm copying", tone: "border-confirmed bg-confirmed text-white" },
  { status: "CLEARED", label: "Clear", tone: "border-cleared bg-cleared text-white" },
  { status: "UNREVIEWED", label: "Reset", tone: "border-ink bg-ink text-paper" },
];

/**
 * Reviewer decision. The server replaces the whole review each time (status + note),
 * so this sends both; picking a status only changes the draft until Save.
 */
export function ReviewPanel({
  pairId,
  status,
  note,
  onSaved,
}: {
  pairId: number;
  status: ReviewStatus;
  note: string | null;
  onSaved: () => void;
}) {
  const [draftStatus, setDraftStatus] = useState(status);
  const [draftNote, setDraftNote] = useState(note ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const dirty = draftStatus !== status || draftNote.trim() !== (note ?? "");

  async function save() {
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      await api.pairs.review(pairId, { status: draftStatus, note: draftNote.trim() || null });
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save the review.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-5">
      <SectionTitle aside={<ReviewChip status={status} />}>Review</SectionTitle>
      <div role="group" aria-label="Decision" className="flex flex-wrap gap-2">
        {CHOICES.map((c) => {
          const on = draftStatus === c.status;
          return (
            <button
              key={c.status}
              type="button"
              aria-pressed={on}
              onClick={() => {
                setDraftStatus(c.status);
                setSaved(false);
              }}
              className={`rounded-md border px-3 py-1.5 text-sm font-medium transition-colors ${on ? c.tone : "border-rule bg-sheet hover:border-ink/40"}`}
            >
              {on && "✓ "}
              {c.label}
            </button>
          );
        })}
      </div>
      <label htmlFor="review-note" className="mt-4 block text-sm font-medium">
        Note
      </label>
      <textarea
        id="review-note"
        value={draftNote}
        maxLength={NOTE_LIMIT}
        onChange={(e) => {
          setDraftNote(e.target.value);
          setSaved(false);
        }}
        rows={3}
        placeholder="Why you decided this (optional). Visible only to you."
        className="mt-1.5 w-full rounded-md border border-rule bg-sheet px-3 py-2 text-sm focus:border-ink"
      />
      <div className="mt-3 flex items-center gap-3">
        <Button onClick={save} disabled={busy || !dirty}>
          {busy ? "Saving…" : "Save review"}
        </Button>
        {saved && !dirty && (
          <span role="status" className="text-sm text-cleared">
            Saved
          </span>
        )}
      </div>
      {error && (
        <div className="mt-3">
          <ErrorNote>{error}</ErrorNote>
        </div>
      )}
    </Card>
  );
}
