"""Per-pair similarity scores (SPEC 7.8)."""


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
