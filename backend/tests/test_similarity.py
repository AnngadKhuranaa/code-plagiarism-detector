"""End-to-end behaviour of normalise -> winnow -> starter exclusion -> score."""

import pytest

from core.config import Settings
from detection.normalize import SourceLanguage, normalize
from detection.scoring import winnow_score
from detection.starter import exclude_starter, starter_hashes
from detection.winnow import winnow
from tests.samples import (
    ORIGINAL_CPP,
    ORIGINAL_PY,
    REFORMATTED_CPP,
    REFORMATTED_PY,
    RENAMED_CPP,
    RENAMED_PY,
    STARTER_PY,
    STARTER_STUDENT_A,
    STARTER_STUDENT_B,
    UNRELATED_CPP,
    UNRELATED_PY,
)

SETTINGS = Settings()
K, W, M = SETTINGS.winnow_k, SETTINGS.winnow_w, SETTINGS.candidate_min_shared_fingerprints
PY, CPP = SourceLanguage.PYTHON, SourceLanguage.CPP


def hashes(
    source: str, language: SourceLanguage, excluded: frozenset[int] = frozenset()
) -> set[int]:
    fingerprints = winnow(normalize(source, language).tokens, K, W)
    return {fp.hash for fp in exclude_starter(fingerprints, excluded)}


def compare(a: set[int], b: set[int]) -> tuple[int, float]:
    shared = len(a & b)
    return shared, winnow_score(shared, len(a), len(b))


@pytest.mark.parametrize(
    ("original", "copy", "language", "expected"),
    [
        (ORIGINAL_PY, RENAMED_PY, PY, 1.0),
        (ORIGINAL_CPP, RENAMED_CPP, CPP, 1.0),
        (ORIGINAL_CPP, REFORMATTED_CPP, CPP, 1.0),
        (ORIGINAL_PY, REFORMATTED_PY, PY, 1.0),
    ],
)
def test_copies_match(original: str, copy: str, language: SourceLanguage, expected: float) -> None:
    shared, score = compare(hashes(original, language), hashes(copy, language))

    assert shared >= M
    assert score == expected


@pytest.mark.parametrize(
    ("a", "b", "language"), [(ORIGINAL_PY, UNRELATED_PY, PY), (ORIGINAL_CPP, UNRELATED_CPP, CPP)]
)
def test_unrelated_solutions_do_not_match(a: str, b: str, language: SourceLanguage) -> None:
    shared, score = compare(hashes(a, language), hashes(b, language))

    assert shared < M
    assert score < 0.1


def test_starter_code_does_not_cause_matches() -> None:
    without = compare(hashes(STARTER_STUDENT_A, PY), hashes(STARTER_STUDENT_B, PY))
    assert without[0] >= M  # the template alone would make them a candidate pair

    excluded = starter_hashes(STARTER_PY, PY, K)
    shared, _ = compare(
        hashes(STARTER_STUDENT_A, PY, excluded), hashes(STARTER_STUDENT_B, PY, excluded)
    )

    assert shared < M


def test_starter_exclusion_keeps_copied_solution_code() -> None:
    excluded = starter_hashes(STARTER_PY, PY, K)
    a = hashes(STARTER_STUDENT_A, PY, excluded)
    copy = hashes(STARTER_STUDENT_A.replace("result", "out").replace("size", "n"), PY, excluded)

    shared, score = compare(a, copy)

    assert shared >= M
    assert score == 1.0


def test_starter_hashes_empty_without_starter() -> None:
    assert starter_hashes(None, PY, K) == frozenset()
    assert starter_hashes("   \n", PY, K) == frozenset()
