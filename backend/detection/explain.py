"""Plain-language explanation of a pair's scores (SPEC 7.10)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PairEvidence:
    name_a: str
    name_b: str
    shared_fingerprints: int
    fingerprints_a: int
    fingerprints_b: int
    winnow_score: float
    ast_score: float | None
    ast_blocks: int  # matched structural blocks after merging
    embed_score: float | None
    final_score: float
    threshold: float
    flagged: bool
    strongest: str | None  # detector with the largest weighted contribution
    lines_a: int  # lines of A inside matched blocks
    loc_a: int
    lines_b: int
    loc_b: int


_DETECTOR_NAMES = {
    "winnow": "copied token sequences",
    "ast": "identical code structure",
    "embed": "semantic similarity",
}


def _percent(part: int, whole: int) -> int:
    return round(100 * part / whole) if whole else 0


def explain(e: PairEvidence) -> str:
    verdict = "Flagged" if e.flagged else "Not flagged"
    comparison = "≥" if e.flagged else "<"
    sentences = [f"{verdict}: overall score {e.final_score:.2f} {comparison} {e.threshold:.2f}."]

    if e.shared_fingerprints:
        smaller, larger, count = (
            (e.name_a, e.name_b, e.fingerprints_a)
            if e.fingerprints_a <= e.fingerprints_b
            else (e.name_b, e.name_a, e.fingerprints_b)
        )
        sentences.append(
            f"{_percent(e.shared_fingerprints, count)}% of {smaller}'s token fingerprints "
            f"({e.shared_fingerprints} of {count}) also appear in {larger}'s code, "
            "after renaming and reformatting are ignored."
        )
    else:
        sentences.append("No token sequences are shared.")

    if e.ast_blocks:
        blocks = "block has" if e.ast_blocks == 1 else "blocks have"
        sentences.append(
            f"{e.ast_blocks} code {blocks} identical structure "
            f"(structural similarity {e.ast_score or 0:.2f})."
        )
    if e.lines_a or e.lines_b:
        sentences.append(
            f"Matched blocks cover {e.lines_a} of {e.name_a}'s {e.loc_a} lines "
            f"({_percent(e.lines_a, e.loc_a)}%) and {e.lines_b} of {e.name_b}'s {e.loc_b} "
            f"({_percent(e.lines_b, e.loc_b)}%)."
        )
    if e.embed_score is not None:
        sentences.append(f"Semantic similarity of the code is {e.embed_score:.2f}.")

    if e.flagged and e.strongest:
        sentences.append(f"Strongest evidence: {_DETECTOR_NAMES[e.strongest]}.")
        if e.strongest == "embed" and e.winnow_score < 0.2:
            sentences.append(
                "Few exact matches but very similar logic: the code may have been rewritten."
            )
    return " ".join(sentences)
