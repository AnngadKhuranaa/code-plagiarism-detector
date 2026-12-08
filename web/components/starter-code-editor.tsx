"use client";

import { useRef, useState } from "react";
import { MAX_STARTER_CODE_CHARS } from "@/lib/limits";
import { count } from "@/lib/format";
import { Button } from "./ui";

/**
 * Paste-or-upload editor for the instructor's starter (template) code. Code matching
 * this is excluded from every submission before comparison. Files are read in the
 * browser (FileReader) and only sent when the form is saved.
 */
export function StarterCodeEditor({
  value,
  onChange,
  id = "starter-code",
}: {
  value: string;
  onChange: (value: string) => void;
  id?: string;
}) {
  const gutter = useRef<HTMLDivElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const [fileError, setFileError] = useState("");
  const lines = Math.max(1, value.split("\n").length);
  const tooLong = value.length > MAX_STARTER_CODE_CHARS;

  async function load(f: File | undefined) {
    if (!f) return;
    setFileError("");
    if (f.size > MAX_STARTER_CODE_CHARS * 4) {
      setFileError("That file is too large to be starter code.");
      return;
    }
    const text = await f.text();
    if (text.includes("\u0000")) {
      setFileError("That looks like a binary file, not source code.");
      return;
    }
    onChange(text);
  }

  return (
    <div>
      <div className="flex overflow-hidden rounded-md border border-rule bg-sheet focus-within:border-ink">
        <div
          ref={gutter}
          aria-hidden="true"
          className="num select-none overflow-hidden border-r border-rule bg-wash px-2 py-2 text-right text-xs leading-5 text-muted"
          style={{ height: "14rem" }}
        >
          {Array.from({ length: lines }, (_, i) => (
            <div key={i}>{i + 1}</div>
          ))}
        </div>
        <textarea
          id={id}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onScroll={(e) => {
            if (gutter.current) gutter.current.scrollTop = e.currentTarget.scrollTop;
          }}
          spellCheck={false}
          wrap="off"
          placeholder="Paste the code you gave students, or upload a file. Optional."
          className="num h-56 flex-1 resize-y overflow-auto bg-transparent px-3 py-2 text-xs leading-5 outline-none"
          style={{ tabSize: 4 }}
        />
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-3 text-xs">
        <input
          ref={file}
          type="file"
          className="sr-only"
          tabIndex={-1}
          aria-label="Upload starter code file"
          accept=".c,.cc,.cpp,.cxx,.h,.hpp,.py,.txt"
          onChange={(e) => {
            void load(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <Button variant="secondary" className="!px-2.5 !py-1 text-xs" onClick={() => file.current?.click()}>
          Upload file
        </Button>
        {value && (
          <Button variant="ghost" className="!px-2.5 !py-1 text-xs" onClick={() => onChange("")}>
            Clear
          </Button>
        )}
        <span className={`num ml-auto ${tooLong ? "font-medium text-confirmed" : "text-muted"}`}>
          {count(value.length)} / {count(MAX_STARTER_CODE_CHARS)} characters
          {tooLong && " — too long"}
        </span>
      </div>
      {fileError && (
        <p role="alert" className="mt-1 text-xs text-confirmed">
          {fileError}
        </p>
      )}
    </div>
  );
}
