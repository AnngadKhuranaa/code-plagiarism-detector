"""Structural subtree hashing, ast_score and mapping matches back to lines."""

import pytest

from core.config import Settings
from detection.ast_profile import SubtreeOccurrence, SubtreeProfile, build_profile, matched_subtrees
from detection.normalize import SourceLanguage, parse_source
from detection.scoring import ast_score
from detection.starter import starter_subtree_hashes
from tests.samples import (
    ORIGINAL_CPP,
    ORIGINAL_PY,
    REFORMATTED_CPP,
    REFORMATTED_PY,
    RENAMED_CPP,
    RENAMED_PY,
    REORDERED_CPP,
    REORDERED_PY,
    STARTER_PY,
    STARTER_STUDENT_A,
    STARTER_STUDENT_B,
    UNRELATED_CPP,
    UNRELATED_PY,
    loop_program,
)

MIN_NODES = Settings().ast_min_subtree_nodes
PY, CPP = SourceLanguage.PYTHON, SourceLanguage.CPP


def profile(
    source: str,
    language: SourceLanguage = PY,
    min_nodes: int = MIN_NODES,
    excluded: frozenset[int] = frozenset(),
) -> SubtreeProfile:
    return build_profile([("main", parse_source(source, language))], language, min_nodes, excluded)


def score(a: str, b: str, language: SourceLanguage = PY) -> float:
    return ast_score(profile(a, language), profile(b, language))


def lines_of(source: str, first: str, last: str) -> tuple[int, int]:
    """1-based line range from the line containing ``first`` to the next containing ``last``."""
    rows = source.split("\n")
    start = next(i for i, row in enumerate(rows) if first in row)
    end = next(i for i in range(start, len(rows)) if last in rows[i])
    return start + 1, end + 1


@pytest.mark.parametrize(
    ("a", "b", "language"),
    [
        (ORIGINAL_PY, RENAMED_PY, PY),
        (ORIGINAL_PY, REFORMATTED_PY, PY),
        (ORIGINAL_CPP, RENAMED_CPP, CPP),
        (ORIGINAL_CPP, REFORMATTED_CPP, CPP),
    ],
)
def test_renaming_and_layout_do_not_change_the_profile(
    a: str, b: str, language: SourceLanguage
) -> None:
    assert profile(a, language).counts() == profile(b, language).counts()
    assert score(a, b, language) == 1.0


def test_operators_are_part_of_the_structure() -> None:
    plus = profile("total += values[i] + weights[i] * scale\n", min_nodes=5)
    minus = profile("total += values[i] - weights[i] * scale\n", min_nodes=5)

    assert plus.counts() != minus.counts()


@pytest.mark.parametrize(
    ("a", "b", "language", "minimum"),
    [
        (ORIGINAL_PY, REORDERED_PY, PY, 0.95),
        # C++ needs forward declarations to reorder, which are genuinely new code.
        (ORIGINAL_CPP, REORDERED_CPP, CPP, 0.75),
    ],
)
def test_reordered_functions_still_score_high(
    a: str, b: str, language: SourceLanguage, minimum: float
) -> None:
    assert score(a, b, language) >= minimum


def test_loop_body_changes_reduce_the_score_proportionally() -> None:
    original = profile(loop_program(0))
    scores = [ast_score(original, profile(loop_program(changed))) for changed in range(9)]
    drop = [1.0 - s for s in scores]

    assert scores[0] == 1.0
    assert all(later < earlier for earlier, later in zip(scores, scores[1:], strict=False))
    assert drop[1] < 0.2  # one rewritten line out of eight is not a cliff
    assert 0.4 <= drop[4] / drop[8] <= 0.75  # half the body costs about half as much
    assert scores[8] > score(ORIGINAL_PY, UNRELATED_PY)  # the rest still matches


def test_dead_code_insertion_keeps_a_copy_recognisable() -> None:
    padded = ORIGINAL_PY
    for header in ("def read_scores(path):\n", "def average(values):\n", "def main():\n"):
        padded = padded.replace(
            header, header + "    unused = [k * 2 for k in range(9) if k % 3]\n"
        )

    assert score(ORIGINAL_PY, padded) >= 0.6


@pytest.mark.parametrize(
    ("a", "b", "language"), [(ORIGINAL_PY, UNRELATED_PY, PY), (ORIGINAL_CPP, UNRELATED_CPP, CPP)]
)
def test_unrelated_code_scores_low(a: str, b: str, language: SourceLanguage) -> None:
    assert score(a, b, language) < 0.1


def test_minimum_subtree_size() -> None:
    small, large = profile(ORIGINAL_PY, min_nodes=5), profile(ORIGINAL_PY, min_nodes=30)

    assert all(o.size >= 30 for places in large.occurrences.values() for o in places)
    assert large.occurrences.keys() < small.occurrences.keys()
    assert profile("x = 1\n").occurrences == {}  # 6 nodes, module included
    assert ast_score(profile("x = 1\n"), profile("x = 1\n")) == 0.0
    with pytest.raises(ValueError):
        profile("x = 1", min_nodes=0)


def test_repetition_does_not_inflate_the_score() -> None:
    once = "def f(values):\n    total += values[i] * weights[i]\n    return total\n"
    many = "def f(values):\n" + "    total += values[i] * weights[i]\n" * 5 + "    return total\n"

    assert score(once, many) < 0.5


def test_starter_code_is_excluded() -> None:
    excluded = starter_subtree_hashes(STARTER_PY, PY, MIN_NODES)
    with_starter = score(STARTER_STUDENT_A, STARTER_STUDENT_B)
    without = ast_score(
        profile(STARTER_STUDENT_A, excluded=excluded), profile(STARTER_STUDENT_B, excluded=excluded)
    )

    assert with_starter > 0.5
    assert without < 0.1
    assert starter_subtree_hashes(None, PY, MIN_NODES) == frozenset()


def test_matches_map_back_to_moved_functions() -> None:
    matches = matched_subtrees(profile(ORIGINAL_PY), profile(REORDERED_PY))
    pairs = {(m.lines_a, m.lines_b) for m in matches}

    for first, last in [
        ("def read_scores", "return scores"),
        ("def average", "return sum(values)"),
        ("def grade", 'return "F"'),
        ("def main", "print(f"),
    ]:
        assert (lines_of(ORIGINAL_PY, first, last), lines_of(REORDERED_PY, first, last)) in pairs
    assert all(m.file_a == m.file_b == "main" for m in matches)


def test_nested_matches_are_not_repeated() -> None:
    matches = matched_subtrees(profile(ORIGINAL_PY), profile(RENAMED_PY))

    # Everything matches, so the whole module is the one region reported.
    whole = ((1, ORIGINAL_PY.count("\n")), (1, RENAMED_PY.count("\n")))
    assert [(m.lines_a, m.lines_b) for m in matches] == [whole]


def test_partial_copy_reports_only_the_copied_part() -> None:
    copied = ORIGINAL_PY.split("def grade")[0]  # read_scores and average only
    other = copied + UNRELATED_PY

    matches = matched_subtrees(profile(ORIGINAL_PY), profile(other))
    found = {m.lines_a for m in matches}

    copied_lines = {
        lines_of(ORIGINAL_PY, "def read_scores", "return scores"),
        lines_of(ORIGINAL_PY, "def average", "return sum(values)"),
    }
    assert found >= copied_lines
    # Anything else is a small common idiom, such as "x = f(sys.argv[1])".
    assert all(m.size < 20 for m in matches if m.lines_a not in copied_lines)


def test_profiles_span_files_and_round_trip_through_json() -> None:
    files = [
        ("a.py", parse_source(ORIGINAL_PY, PY)),
        ("lib/b.py", parse_source(UNRELATED_PY, PY)),
    ]
    built = build_profile(files, PY, MIN_NODES)
    counts, locations = built.to_json()

    assert {o.file for places in built.occurrences.values() for o in places} == {"a.py", "lib/b.py"}
    assert SubtreeProfile.from_json(locations) == built
    assert counts == {str(h): n for h, n in built.counts().items()}
    assert isinstance(built.occurrences[next(iter(built.occurrences))][0], SubtreeOccurrence)


def test_deep_nesting_does_not_overflow() -> None:
    source = "x = " + "[" * 5000 + "]" * 5000 + "\n"

    assert profile(source).occurrences
