"""Copy clusters (SPEC 7.11): groups of students connected by flagged pairs.

Connected components answer "who copied with whom". In a large component, one
weak link (two students sharing a common textbook solution, say) can chain
unrelated copy rings together, so components of at least ``louvain_min_size``
members are split into Louvain communities, weighted by pair score.
"""

from collections.abc import Iterable
from dataclasses import dataclass

import networkx as nx
from networkx.algorithms.community import louvain_communities


@dataclass(frozen=True)
class ClusterGroup:
    members: tuple[int, ...]  # sorted submission ids
    max_score: float  # highest flagged pair score inside the cluster


def find_clusters(
    edges: Iterable[tuple[int, int, float]],
    louvain_min_size: int,
    resolution: float,
    seed: int,
) -> list[ClusterGroup]:
    """Clusters of two or more members, strongest first, from (a, b, score) edges."""
    graph: nx.Graph[int] = nx.Graph()
    for a, b, score in edges:
        if a != b:
            graph.add_edge(a, b, weight=score)

    groups: list[set[int]] = []
    for component in nx.connected_components(graph):
        if len(component) >= louvain_min_size:
            sub = graph.subgraph(component)
            groups.extend(
                louvain_communities(sub, weight="weight", resolution=resolution, seed=seed)
            )
        else:
            groups.append(set(component))

    clusters = []
    for group in groups:
        if len(group) < 2:
            continue
        inside = graph.subgraph(group)
        score = max(float(inside.edges[a, b]["weight"]) for a, b in inside.edges)
        clusters.append(ClusterGroup(tuple(sorted(group)), score))
    return sorted(clusters, key=lambda c: (-c.max_score, c.members))
