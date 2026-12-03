"""Per-pair similarity scores (SPEC 7.8)."""

from detection.ast_profile import SubtreeProfile


def winnow_score(shared: int, fingerprints_a: int, fingerprints_b: int) -> float:
    """Shared fingerprints over the smaller submission's count, in [0, 1].

    Counts are of distinct hashes. Dividing by the smaller count means that a short
    submission copied entirely into a longer one still scores 1.0.
    """
    if min(shared, fingerprints_a, fingerprints_b) < 0:
        raise ValueError("counts cannot be negative")
    smaller = min(fingerprints_a, fingerprints_b)
    if smaller == 0:
        return 0.0
    return min(shared / smaller, 1.0)


def ast_score(a: SubtreeProfile, b: SubtreeProfile) -> float:
    """Weighted Jaccard of two subtree multisets, each subtree weighted by 1 / size.

    ``sum(w * min(count_a, count_b)) / sum(w * max(count_a, count_b))``. Counting
    with min/max means repeating a subtree cannot inflate the score.

    Why 1 / size: a large subtree (a function, the whole module) is already implied
    by the smaller subtrees inside it, and a single edit changes the hash of every
    subtree enclosing it. With equal weights, one inserted dead line per function
    takes a copy from 1.0 to about 0.4; with 1 / size the enclosing subtrees count
    for little and the score falls in proportion to the code actually changed.
    """
    numerator = denominator = 0.0
    for value in a.occurrences.keys() | b.occurrences.keys():
        in_a, in_b = a.occurrences.get(value, []), b.occurrences.get(value, [])
        weight = 1.0 / (in_a or in_b)[0].size  # equal hashes mean equal shapes and sizes
        numerator += weight * min(len(in_a), len(in_b))
        denominator += weight * max(len(in_a), len(in_b))
    return numerator / denominator if denominator else 0.0
