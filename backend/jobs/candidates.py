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


def fingerprint_candidates(session: Session, batch_id: int, min_shared: int) -> list[CandidatePair]:
    rows = session.execute(_CANDIDATES_SQL, {"batch_id": batch_id, "min_shared": min_shared})
    return [CandidatePair(*row) for row in rows]
