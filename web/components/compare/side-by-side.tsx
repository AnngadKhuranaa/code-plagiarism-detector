"use client";

import { useState } from "react";
import { detectorLabel, lineRange } from "@/lib/regions";
import type { PairDetail } from "@/lib/types";
import { Button, Card, Empty } from "../ui";
import { CodePane, type Reveal } from "./code-pane";

/**
 * Two editors plus the list of matched blocks. Choosing a block (click in either
 * editor, the list, or Previous/Next) opens the right file on both sides and
 * scrolls each to its half of the match, so the reviewer always sees the pair.
 */
export function SideBySide({ pair }: { pair: PairDetail }) {
  const { regions } = pair;
  const [pathA, setPathA] = useState(regions[0]?.file_a ?? pair.a.files[0]?.path ?? "");
  const [pathB, setPathB] = useState(regions[0]?.file_b ?? pair.b.files[0]?.path ?? "");
  const [active, setActive] = useState<number | null>(regions.length ? 0 : null);
  const [revealA, setRevealA] = useState<Reveal | null>(regions[0] ? { line: regions[0].lines_a[0], nonce: 0 } : null);
  const [revealB, setRevealB] = useState<Reveal | null>(regions[0] ? { line: regions[0].lines_b[0], nonce: 0 } : null);
  const [nonce, setNonce] = useState(1);

  function choose(index: number) {
    const r = regions[index];
    setActive(index);
    setPathA(r.file_a);
    setPathB(r.file_b);
    setRevealA({ line: r.lines_a[0], nonce });
    setRevealB({ line: r.lines_b[0], nonce });
    setNonce(nonce + 1);
  }
  const step = (by: number) => choose(active === null ? 0 : (active + by + regions.length) % regions.length);

  return (
    <div>
      <div className="grid gap-4 lg:grid-cols-2">
        {(["a", "b"] as const).map((side) => (
          <Card key={side} className="h-[34rem] overflow-hidden">
            <CodePane
              side={side}
              submission={pair[side]}
              path={side === "a" ? pathA : pathB}
              onPath={side === "a" ? setPathA : setPathB}
              regions={regions}
              active={active}
              reveal={side === "a" ? revealA : revealB}
              onPick={choose}
            />
          </Card>
        ))}
      </div>

      <div className="mt-4">
        {regions.length === 0 ? (
          <Empty>No matching blocks were recorded for this pair, so nothing is highlighted.</Empty>
        ) : (
          <Card className="p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-sm font-semibold">
                Matched blocks <span className="num font-normal text-muted">({regions.length})</span>
              </h3>
              <div className="flex items-center gap-2">
                <span className="num text-sm text-muted" role="status">
                  {active === null ? "None selected" : `Block ${active + 1} of ${regions.length}`}
                </span>
                <Button variant="secondary" onClick={() => step(-1)} aria-label="Previous matched block">
                  ← Prev
                </Button>
                <Button variant="secondary" onClick={() => step(1)} aria-label="Next matched block">
                  Next →
                </Button>
              </div>
            </div>
            <ol className="max-h-48 space-y-1 overflow-auto">
              {regions.map((r, i) => (
                <li key={i}>
                  <button
                    type="button"
                    onClick={() => choose(i)}
                    aria-current={i === active ? "true" : undefined}
                    className={`flex w-full flex-wrap items-baseline gap-x-4 gap-y-0.5 rounded px-2 py-1.5 text-left text-sm hover:bg-wash ${i === active ? "marker font-medium" : ""}`}
                  >
                    <span className="num w-6 text-muted">{i + 1}</span>
                    <span className="num">
                      {pair.a.student_key} <span className="text-muted">{r.file_a}</span> lines {lineRange(r.lines_a)}
                    </span>
                    <span aria-hidden="true">↔</span>
                    <span className="num">
                      {pair.b.student_key} <span className="text-muted">{r.file_b}</span> lines {lineRange(r.lines_b)}
                    </span>
                    <span className="ml-auto text-xs text-muted">{detectorLabel(r.detector)}</span>
                  </button>
                </li>
              ))}
            </ol>
          </Card>
        )}
      </div>
    </div>
  );
}
