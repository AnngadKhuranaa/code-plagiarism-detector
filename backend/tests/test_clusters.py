from itertools import combinations

from detection.clusters import ClusterGroup, find_clusters


def clusters(edges: list[tuple[int, int, float]], louvain_min_size: int = 20) -> list[ClusterGroup]:
    return find_clusters(edges, louvain_min_size, resolution=1.0, seed=42)


def test_connected_components_become_clusters() -> None:
    edges = [(1, 2, 0.9), (2, 3, 0.8), (7, 9, 0.95)]

    assert clusters(edges) == [ClusterGroup((7, 9), 0.95), ClusterGroup((1, 2, 3), 0.9)]


def test_chain_of_copies_is_one_cluster() -> None:
    # 1 copied from 2, 3 copied from 1: all three belong together.
    assert clusters([(2, 1, 0.97), (1, 3, 0.81)]) == [ClusterGroup((1, 2, 3), 0.97)]


def test_no_edges_and_self_loops() -> None:
    assert clusters([]) == []
    assert clusters([(4, 4, 1.0)]) == []


def ring(members: range, score: float) -> list[tuple[int, int, float]]:
    return [(a, b, score) for a, b in combinations(members, 2)]


def test_large_component_is_split_into_communities() -> None:
    # Two copy rings of five, joined by one weaker flagged pair.
    edges = ring(range(1, 6), 0.95) + ring(range(11, 16), 0.9) + [(5, 11, 0.76)]

    split = clusters(edges, louvain_min_size=10)
    whole = clusters(edges, louvain_min_size=20)

    assert [c.members for c in split] == [(1, 2, 3, 4, 5), (11, 12, 13, 14, 15)]
    assert [c.max_score for c in split] == [0.95, 0.9]
    assert [c.members for c in whole] == [(1, 2, 3, 4, 5, 11, 12, 13, 14, 15)]


def test_clustering_is_deterministic() -> None:
    edges = ring(range(1, 8), 0.9) + ring(range(8, 15), 0.85) + [(7, 8, 0.8), (3, 12, 0.77)]

    assert clusters(edges, louvain_min_size=5) == clusters(edges, louvain_min_size=5)
