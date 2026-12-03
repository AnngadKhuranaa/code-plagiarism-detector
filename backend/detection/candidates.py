"""Candidate pairs from several generators, merged (SPEC 7.7)."""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass
class CandidateSources:
    fingerprints: bool = False  # shared at least M fingerprints
    neighbours: bool = False  # one is among the other's K nearest embeddings


def union_candidates(
    fingerprint_pairs: Iterable[tuple[int, int]],
    neighbour_pairs: Iterable[tuple[int, int]],
) -> dict[tuple[int, int], CandidateSources]:
    """Every pair found by either generator, once, as (smaller id, larger id).

    Nearest-neighbour results are directed (b is among a's neighbours) and the same
    pair often appears both ways and from both generators; self pairs are dropped.
    The result is sorted by pair.
    """
    merged: dict[tuple[int, int], CandidateSources] = {}
    for pairs, field in ((fingerprint_pairs, "fingerprints"), (neighbour_pairs, "neighbours")):
        for a, b in pairs:
            if a == b:
                continue
            key = (a, b) if a < b else (b, a)
            setattr(merged.setdefault(key, CandidateSources()), field, True)
    return dict(sorted(merged.items()))
