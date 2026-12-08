"use client";

import Editor, { loader, type OnMount } from "@monaco-editor/react";
import { useEffect, useRef, useState } from "react";
import { blockAt, fileOf, linesOf, type Side } from "@/lib/regions";
import type { Region, Submission } from "@/lib/types";
import { defineTheme, THEME } from "./monaco-setup";

const MONACO_LANG = { CPP: "cpp", PYTHON: "python", JAVA: "java" } as const;

type Monaco = Parameters<OnMount>[1];
type CodeEditor = Parameters<OnMount>[0];

export interface Reveal {
  line: number;
  nonce: number; // a new nonce re-triggers the scroll even to the same line
}

/**
 * One read-only editor. Matched blocks of the open file are painted as highlighter
 * lines; the active block is stronger. Clicking a highlighted line reports its block.
 * `regions` is the full list for the pair, so block numbers are stable across files.
 */
export function CodePane({
  side,
  submission,
  path,
  onPath,
  regions,
  active,
  reveal,
  onPick,
}: {
  side: Side;
  submission: Submission;
  path: string;
  onPath: (path: string) => void;
  regions: Region[];
  active: number | null;
  reveal: Reveal | null;
  onPick: (index: number) => void;
}) {
  const file = submission.files.find((f) => f.path === path) ?? submission.files[0];
  const editor = useRef<CodeEditor | null>(null);
  const monaco = useRef<Monaco | null>(null);
  const decorations = useRef<ReturnType<CodeEditor["createDecorationsCollection"]> | null>(null);
  const [ready, setReady] = useState(false);
  const [broken, setBroken] = useState(false);

  // Latest props for the click handler, which Monaco registers only once.
  const latest = useRef({ regions, path: file?.path ?? "", onPick });
  useEffect(() => {
    latest.current = { regions, path: file?.path ?? "", onPick };
  });

  useEffect(() => {
    loader.init().catch(() => setBroken(true));
  }, []);

  const handleMount: OnMount = (instance, instanceMonaco) => {
    editor.current = instance;
    monaco.current = instanceMonaco;
    const family = getComputedStyle(document.body).getPropertyValue("--font-jetbrains").trim();
    instance.updateOptions({ fontFamily: family ? `${family}, monospace` : "monospace" });
    instance.onMouseDown((e) => {
      const line = e.target.position?.lineNumber;
      if (!line) return;
      const block = blockAt(latest.current.regions, side, latest.current.path, line);
      if (block !== null) latest.current.onPick(block);
    });
    setReady(true);
  };

  // Paint highlights whenever the file, the blocks or the active block change.
  useEffect(() => {
    if (!ready || !editor.current || !monaco.current || !file) return;
    const range = monaco.current.Range;
    const next = regions.flatMap((r, i) => {
      if (fileOf(r, side) !== file.path) return [];
      const [from, to] = linesOf(r, side);
      const isActive = i === active;
      return [
        {
          range: new range(from, 1, to, 1),
          options: {
            isWholeLine: true,
            className: isActive ? "match-line match-line-active" : "match-line",
            linesDecorationsClassName: isActive ? "match-gutter match-gutter-active" : "match-gutter",
            hoverMessage: { value: `Matched block ${i + 1} — click to jump to its counterpart` },
          },
        },
      ];
    });
    decorations.current?.clear();
    decorations.current = editor.current.createDecorationsCollection(next);
  }, [ready, regions, active, file, side]);

  // Scroll to the revealed block (after the file switch has landed).
  useEffect(() => {
    if (!ready || !reveal || !editor.current) return;
    const frame = requestAnimationFrame(() => editor.current?.revealLineInCenter(reveal.line));
    return () => cancelAnimationFrame(frame);
  }, [ready, reveal]);

  if (!file) {
    return <div className="flex h-full items-center justify-center text-sm text-muted">This submission has no readable files.</div>;
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between gap-3 border-b border-rule bg-wash px-3 py-2">
        <div className="min-w-0">
          <p className="num truncate text-sm font-semibold">{submission.student_key}</p>
          <p className="num text-xs text-muted">
            {submission.loc} lines of code{submission.parse_ok === false && " · parse errors"}
          </p>
        </div>
        {submission.files.length > 1 ? (
          <select
            aria-label={`File in ${submission.student_key}'s submission`}
            value={file.path}
            onChange={(e) => onPath(e.target.value)}
            className="num max-w-[50%] rounded border border-rule bg-sheet px-2 py-1 text-xs"
          >
            {submission.files.map((f) => (
              <option key={f.path} value={f.path}>
                {f.path}
              </option>
            ))}
          </select>
        ) : (
          <span className="num truncate text-xs text-muted">{file.path}</span>
        )}
      </div>
      <div className="min-h-0 flex-1" aria-label={`Code of ${submission.student_key}, file ${file.path}`}>
        {broken ? (
          <pre className="num h-full overflow-auto p-3 text-xs leading-5">{file.content}</pre>
        ) : (
          <Editor
            path={`${side}:${submission.id}:${file.path}`}
            value={file.content}
            language={MONACO_LANG[file.lang]}
            theme={THEME}
            beforeMount={defineTheme}
            onMount={handleMount}
            loading={<p className="p-4 text-sm text-muted">Loading editor…</p>}
            options={{
              readOnly: true,
              domReadOnly: true,
              minimap: { enabled: false },
              scrollBeyondLastLine: false,
              fontSize: 13,
              lineHeight: 20,
              renderLineHighlight: "none",
              glyphMargin: false,
              folding: false,
              lineDecorationsWidth: 6,
              overviewRulerLanes: 0,
              wordWrap: "off",
              automaticLayout: true,
              contextmenu: false,
              scrollbar: { alwaysConsumeMouseWheel: false },
            }}
          />
        )}
      </div>
    </div>
  );
}
