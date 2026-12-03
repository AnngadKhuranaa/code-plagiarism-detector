from dataclasses import replace

from detection.explain import PairEvidence, explain

COPY = PairEvidence(
    name_a="alice",
    name_b="bob",
    shared_fingerprints=42,
    fingerprints_a=60,
    fingerprints_b=50,
    winnow_score=0.84,
    ast_score=0.91,
    ast_blocks=3,
    embed_score=0.97,
    final_score=0.84,
    threshold=0.75,
    flagged=True,
    strongest="winnow",
    lines_a=30,
    loc_a=40,
    lines_b=28,
    loc_b=35,
)


def test_flagged_copy() -> None:
    assert explain(COPY) == (
        "Flagged: overall score 0.84 ≥ 0.75. "
        "84% of bob's token fingerprints (42 of 50) also appear in alice's code, "
        "after renaming and reformatting are ignored. "
        "3 code blocks have identical structure (structural similarity 0.91). "
        "Matched blocks cover 30 of alice's 40 lines (75%) and 28 of bob's 35 (80%). "
        "Semantic similarity of the code is 0.97. "
        "Strongest evidence: copied token sequences."
    )


def test_rewrite_found_only_by_meaning() -> None:
    rewrite = replace(
        COPY,
        shared_fingerprints=2,
        winnow_score=0.04,
        ast_blocks=0,
        lines_a=0,
        lines_b=0,
        final_score=0.78,
        strongest="embed",
    )

    text = explain(rewrite)

    assert "4% of bob's token fingerprints" in text
    assert "identical structure" not in text and "Matched blocks" not in text
    assert text.endswith("the code may have been rewritten.")


def test_unrelated_pair() -> None:
    unrelated = replace(
        COPY,
        shared_fingerprints=0,
        winnow_score=0.0,
        ast_blocks=0,
        lines_a=0,
        lines_b=0,
        embed_score=None,
        final_score=0.2,
        flagged=False,
        strongest="ast",
        ast_score=0.22,
    )

    assert explain(unrelated) == (
        "Not flagged: overall score 0.20 < 0.75. No token sequences are shared."
    )
