from detection.candidates import CandidateSources, union_candidates


def test_union_orders_dedupes_and_drops_self_pairs() -> None:
    fingerprints = [(1, 2), (3, 7)]
    neighbours = [(2, 1), (1, 2), (5, 4), (4, 5), (6, 6), (7, 3), (9, 1)]

    result = union_candidates(fingerprints, neighbours)

    assert list(result) == [(1, 2), (1, 9), (3, 7), (4, 5)]
    assert all(a < b for a, b in result)
    assert result[(1, 2)] == CandidateSources(fingerprints=True, neighbours=True)
    assert result[(3, 7)] == CandidateSources(fingerprints=True, neighbours=True)
    assert result[(4, 5)] == CandidateSources(fingerprints=False, neighbours=True)
    assert result[(1, 9)] == CandidateSources(fingerprints=False, neighbours=True)


def test_fingerprint_only_pairs_are_kept() -> None:
    result = union_candidates([(2, 8)], [])

    assert result == {(2, 8): CandidateSources(fingerprints=True, neighbours=False)}


def test_empty_and_self_only() -> None:
    assert union_candidates([], []) == {}
    assert union_candidates([(3, 3)], [(4, 4)]) == {}


def test_counts_cover_every_pair_once() -> None:
    neighbours = [(a, b) for a in range(10) for b in range(10)]  # all directions and selves

    result = union_candidates([], neighbours)

    assert len(result) == 10 * 9 // 2
