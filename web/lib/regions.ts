import type { Region, SourceFile } from "./types";

export type Side = "a" | "b";

export const fileOf = (r: Region, side: Side): string => (side === "a" ? r.file_a : r.file_b);
export const linesOf = (r: Region, side: Side): [number, number] => (side === "a" ? r.lines_a : r.lines_b);

/** Words for the detector label stored on a region ("ast+winnow" -> "structure + tokens"). */
export function detectorLabel(detector: string): string {
  const names: Record<string, string> = { winnow: "tokens", ast: "structure", embed: "semantic" };
  return detector
    .split("+")
    .map((d) => names[d] ?? d)
    .join(" + ");
}

/**
 * The matched block under a clicked line. Blocks from different detectors can
 * overlap, so the narrowest one wins: it is the most specific thing the click can mean.
 */
export function blockAt(regions: Region[], side: Side, file: string, line: number): number | null {
  let best: number | null = null;
  let bestSize = Infinity;
  regions.forEach((r, i) => {
    const [from, to] = linesOf(r, side);
    if (fileOf(r, side) !== file || line < from || line > to) return;
    if (to - from < bestSize) {
      best = i;
      bestSize = to - from;
    }
  });
  return best;
}

/** `[start, end]` as "12–30", or "12" for one line. */
export const lineRange = ([from, to]: [number, number]): string => (from === to ? `${from}` : `${from}–${to}`);

/** The numbered lines of a block, capped so a printed report stays readable. */
export function excerpt(
  files: SourceFile[],
  path: string,
  [from, to]: [number, number],
  cap = 40,
): { lines: { n: number; text: string }[]; hidden: number } {
  const all = (files.find((f) => f.path === path)?.content ?? "").split("\n");
  const end = Math.min(to, from + cap - 1);
  const lines = [];
  for (let n = from; n <= end && n <= all.length; n++) lines.push({ n, text: all[n - 1] });
  return { lines, hidden: Math.max(0, to - end) };
}
