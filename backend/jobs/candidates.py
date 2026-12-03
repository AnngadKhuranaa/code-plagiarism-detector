"""Candidate generation from the fingerprint inverted index (SPEC 7.7)."""

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

# One statement: the (batch_id, hash) index serves as the inverted index, and the
# self-join on hash pairs up only submissions that share at least one fingerprint,
# so pairs with nothing in common are never produced. Counts use distinct hashes.
_CANDIDATES_SQL = text(
    """
    WITH fp AS (
        SELECT DISTINCT submission_id, hash
        FROM fingerprints
        WHERE batch_id = :batch_id
    ),
    totals AS (
        SELECT submission_id, count(*) AS n
        FROM fp
        GROUP BY submission_id
    ),
    shared AS (
        SELECT a.submission_id AS sub_a, b.submission_id AS sub_b, count(*) AS n
        FROM fp AS a
        JOIN fp AS b ON a.hash = b.hash AND a.submission_id < b.submission_id
        GROUP BY a.submission_id, b.submission_id
        HAVING count(*) >= :min_shared
    )
    SELECT s.sub_a, s.sub_b, s.n, ta.n, tb.n
    FROM shared AS s
    JOIN totals AS ta ON ta.submission_id = s.sub_a
    JOIN totals AS tb ON tb.submission_id = s.sub_b
    ORDER BY s.sub_a, s.sub_b
    """
)


@dataclass(frozen=True)
class CandidatePair:
    sub_a: int  # always < sub_b
    sub_b: int
    shared: int
    fingerprints_a: int
    fingerprints_b: int


# For every submission, its K nearest neighbours in the same batch by cosine distance,
# served by the HNSW index. The index covers all batches and the batch filter is
# applied during the scan; iterative scanning (pgvector 0.8+) keeps searching until K
# rows pass the filter instead of returning fewer when other batches crowd the
# nearest candidates.
_NEIGHBOURS_SQL = text(
    """
    SELECT e.submission_id, n.submission_id
    FROM submission_embeddings AS e
    CROSS JOIN LATERAL (
        SELECT other.submission_id
        FROM submission_embeddings AS other
        WHERE other.batch_id = :batch_id AND other.submission_id <> e.submission_id
        ORDER BY other.vector <=> e.vector
        LIMIT :k
    ) AS n
    WHERE e.batch_id = :batch_id
    """
)


def neighbour_candidates(
    session: Session, batch_id: int, k: int, ef_search: int
) -> list[tuple[int, int]]:
    """Directed (submission, neighbour) pairs; may contain both (a, b) and (b, a)."""
    # set_config(..., true) lasts until the end of the current transaction only.
    session.execute(
        text("SELECT set_config('hnsw.ef_search', :ef, true), "
             "set_config('hnsw.iterative_scan', 'relaxed_order', true)"),
        {"ef": str(max(ef_search, k))},
    )  # fmt: skip
    rows = session.execute(_NEIGHBOURS_SQL, {"batch_id": batch_id, "k": k})
    return [(a, b) for a, b in rows]


def fingerprint_candidates(session: Session, batch_id: int, min_shared: int) -> list[CandidatePair]:
    rows = session.execute(_CANDIDATES_SQL, {"batch_id": batch_id, "min_shared": min_shared})
    return [CandidatePair(*row) for row in rows]
