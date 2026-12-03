import itertools

from detection.regions import (
    AST,
    WINNOW,
    LineSpan,
    Region,
    covered_lines,
    fingerprint_regions,
    merge_regions,
)


def match(
    lines_a: tuple[int, int],
    lines_b: tuple[int, int],
    detector: str = WINNOW,
    file_a: str = "a.py",
    file_b: str = "b.py",
) -> Region:
    return Region(file_a, lines_a, file_b, lines_b, frozenset({detector}))


def spans(blocks: list[Region]) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    return [(b.lines_a, b.lines_b) for b in blocks]


def test_overlapping_and_touching_matches_become_one_block() -> None:
    regions = [match((1, 3), (11, 13)), match((3, 5), (13, 15)), match((6, 8), (16, 18))]

    assert spans(merge_regions(regions, gap=0)) == [((1, 8), (11, 18))]


def test_gap_allows_unmatched_lines_between_matches() -> None:
    regions = [match((1, 2), (1, 2)), match((4, 5), (4, 5))]  # line 3 unmatched

    assert spans(merge_regions(regions, gap=1)) == [((1, 5), (1, 5))]
    assert spans(merge_regions(regions, gap=0)) == [((1, 2), (1, 2)), ((4, 5), (4, 5))]
    farther = [match((1, 2), (1, 2)), match((5, 6), (5, 6))]  # lines 3 and 4 unmatched
    assert len(merge_regions(farther, gap=1)) == 2


def test_both_sides_must_be_close() -> None:
    # Consecutive in A, but copied from two distant places in B.
    regions = [match((1, 3), (1, 3)), match((4, 6), (40, 42))]

    assert spans(merge_regions(regions, gap=1)) == [((1, 3), (1, 3)), ((4, 6), (40, 42))]


def test_different_files_are_not_merged() -> None:
    regions = [match((1, 3), (1, 3)), match((2, 4), (2, 4), file_b="c.py")]

    assert [(b.file_a, b.file_b) for b in merge_regions(regions, gap=1)] == [
        ("a.py", "b.py"),
        ("a.py", "c.py"),
    ]


def test_detectors_combine_when_blocks_merge() -> None:
    regions = [
        match((10, 30), (12, 32), AST),  # a whole copied function
        match((14, 16), (16, 18)),  # fingerprints inside it
        match((40, 42), (50, 52)),  # elsewhere, fingerprints only
    ]

    blocks = merge_regions(regions, gap=1)

    assert [(b.lines_a, b.lines_b, b.to_json()["detector"]) for b in blocks] == [
        ((10, 30), (12, 32), "ast+winnow"),
        ((40, 42), (50, 52), "winnow"),
    ]


def test_merging_is_transitive_and_order_independent() -> None:
    regions = [match((1, 2), (1, 2)), match((5, 6), (5, 6)), match((3, 4), (3, 4))]

    results = {tuple(merge_regions(p, gap=0)) for p in itertools.permutations(regions)}

    assert results == {(match((1, 6), (1, 6)),)}
    assert merge_regions([], gap=1) == []


def test_fingerprint_regions_pair_shared_hashes_in_order() -> None:
    in_a = {
        1: [LineSpan("a.py", 3, 4)],
        2: [LineSpan("a.py", 9, 9), LineSpan("a.py", 1, 2)],  # occurs twice in A
        3: [LineSpan("a.py", 7, 8)],  # A only
    }
    in_b = {1: [LineSpan("b.py", 13, 14)], 2: [LineSpan("b.py", 5, 6)]}

    regions = sorted(fingerprint_regions(in_a, in_b), key=lambda r: r.lines_a)

    assert spans(regions) == [((1, 2), (5, 6)), ((3, 4), (13, 14))]
    assert all(r.detectors == {WINNOW} for r in regions)


def test_covered_lines_counts_each_line_once() -> None:
    blocks = [match((1, 10), (1, 5)), match((5, 12), (20, 21))]

    assert covered_lines(blocks, "a") == 12
    assert covered_lines(blocks, "b") == 7
    # Only lines that count as code (here: 2 to 4 of a.py) are counted when given.
    assert covered_lines(blocks, "a", {"a.py": {2, 3, 4, 40}}) == 3
    assert covered_lines(blocks, "b", {}) == 0
