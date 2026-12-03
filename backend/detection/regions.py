"""Matched regions (SPEC 7.9): which lines of A match which lines of B.

Shared fingerprints map back to the k-gram line ranges they came from; matching
AST subtrees bring their own ranges. Both are merged into blocks: two matches join
when they are in the same pair of files and close together on both sides, so a
block is a stretch of A that corresponds to a stretch of B. Matches that are near
each other in A but come from different places in B stay separate.
"""

from collections.abc import Iterable, Mapping, Sequence, Set
from dataclasses import dataclass
from typing import Any

WINNOW = "winnow"
AST = "ast"


@dataclass(frozen=True)
class LineSpan:
    file: str
    start: int
    end: int


@dataclass(frozen=True)
class Region:
    file_a: str
    lines_a: tuple[int, int]
    file_b: str
    lines_b: tuple[int, int]
    detectors: frozenset[str]

    def to_json(self) -> dict[str, Any]:
        return {
            "file_a": self.file_a,
            "lines_a": list(self.lines_a),
            "file_b": self.file_b,
            "lines_b": list(self.lines_b),
            "detector": "+".join(sorted(self.detectors)),  # "ast", "winnow" or "ast+winnow"
        }


def fingerprint_regions(
    spans_a: Mapping[int, Sequence[LineSpan]], spans_b: Mapping[int, Sequence[LineSpan]]
) -> list[Region]:
    """One region per shared fingerprint occurrence.

    A hash seen several times on each side is paired in source order, as AST
    matches are; extra occurrences on one side have no partner.
    """

    def ordered(spans: Sequence[LineSpan]) -> list[LineSpan]:
        return sorted(spans, key=lambda s: (s.file, s.start, s.end))

    regions = []
    for value in spans_a.keys() & spans_b.keys():
        for a, b in zip(ordered(spans_a[value]), ordered(spans_b[value]), strict=False):
            regions.append(
                Region(a.file, (a.start, a.end), b.file, (b.start, b.end), frozenset({WINNOW}))
            )
    return regions


def _near(x: tuple[int, int], y: tuple[int, int], gap: int) -> bool:
    """Overlapping, touching, or separated by at most ``gap`` unmatched lines."""
    return x[0] <= y[1] + gap + 1 and y[0] <= x[1] + gap + 1


def _joinable(x: Region, y: Region, gap: int) -> bool:
    return (
        x.file_a == y.file_a
        and x.file_b == y.file_b
        and _near(x.lines_a, y.lines_a, gap)
        and _near(x.lines_b, y.lines_b, gap)
    )


def _join(x: Region, y: Region) -> Region:
    return Region(
        x.file_a,
        (min(x.lines_a[0], y.lines_a[0]), max(x.lines_a[1], y.lines_a[1])),
        x.file_b,
        (min(x.lines_b[0], y.lines_b[0]), max(x.lines_b[1], y.lines_b[1])),
        x.detectors | y.detectors,
    )


def merge_regions(regions: Iterable[Region], gap: int) -> list[Region]:
    """Merge matches into blocks until no two blocks are joinable; result is sorted.

    Joining can make a block reach one it could not reach before, so merging
    repeats until nothing changes. The result does not depend on input order.
    """
    blocks = sorted(regions, key=lambda r: (r.file_a, r.file_b, r.lines_a, r.lines_b))
    changed = True
    while changed:
        changed = False
        merged: list[Region] = []
        for region in blocks:
            for i, block in enumerate(merged):
                if _joinable(block, region, gap):
                    merged[i] = _join(block, region)
                    changed = True
                    break
            else:
                merged.append(region)
        blocks = sorted(merged, key=lambda r: (r.file_a, r.file_b, r.lines_a, r.lines_b))
    return blocks


def covered_lines(
    blocks: Iterable[Region], side: str, countable: Mapping[str, Set[int]] | None = None
) -> int:
    """Distinct lines covered on side "a" or "b" (blocks may overlap on one side).

    With ``countable`` (file -> line numbers that count, e.g. non-blank lines), only
    those lines are counted, so coverage can be compared with lines of code.
    """
    lines: set[tuple[str, int]] = set()
    for block in blocks:
        file, (start, end) = (
            (block.file_a, block.lines_a) if side == "a" else (block.file_b, block.lines_b)
        )
        allowed = None if countable is None else countable.get(file, set())
        lines.update(
            (file, line) for line in range(start, end + 1) if allowed is None or line in allowed
        )
    return len(lines)
