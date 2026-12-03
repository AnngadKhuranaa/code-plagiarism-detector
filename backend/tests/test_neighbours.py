"""Nearest-neighbour candidates from the HNSW index, against real PostgreSQL."""

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.db import get_engine
from core.models import Submission, SubmissionEmbedding
from jobs.candidates import _NEIGHBOURS_SQL, neighbour_candidates
from tests.conftest import ZipBuilder
from tests.test_api import NewClient, make_assignment, upload

Matrix = np.ndarray


def new_batch(client: TestClient, make_zip: ZipBuilder) -> int:
    _, assignment_id = make_assignment(client)
    return upload(client, assignment_id, make_zip({"a.py": "x = 1"}))


def add_embeddings(session: Session, batch_id: int, vectors: Matrix) -> list[int]:
    ids = []
    for i, vector in enumerate(vectors):
        submission = Submission(
            batch_id=batch_id, student_key=f"s{i}", file_count=1, loc=1, content_hash="0" * 64
        )
        session.add(submission)
        session.flush()
        session.add(
            SubmissionEmbedding(submission_id=submission.id, batch_id=batch_id, vector=vector)
        )
        ids.append(submission.id)
    session.commit()
    return ids


def brute_force(ids: list[int], vectors: Matrix, k: int) -> set[tuple[int, int]]:
    unit = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    similarity = unit @ unit.T
    expected: set[tuple[int, int]] = set()
    for i, source in enumerate(ids):
        order = [j for j in np.argsort(-similarity[i]) if j != i][:k]
        expected.update((source, ids[j]) for j in order)
    return expected


@pytest.mark.parametrize("k", [1, 3, 20])
def test_top_k_matches_brute_force_and_has_no_self_pairs(
    new_client: NewClient, make_zip: ZipBuilder, k: int
) -> None:
    batch_id = new_batch(new_client("a@example.com"), make_zip)
    vectors = np.random.default_rng(0).normal(size=(12, 768))

    with Session(get_engine()) as session:
        ids = add_embeddings(session, batch_id, vectors)
        found = neighbour_candidates(session, batch_id, k, ef_search=100)

    assert all(a != b for a, b in found)
    assert len(found) == len(set(found)) == len(ids) * min(k, len(ids) - 1)
    assert set(found) == brute_force(ids, vectors, k)


def test_other_batches_are_ignored_even_when_they_crowd_the_index(
    new_client: NewClient, make_zip: ZipBuilder
) -> None:
    client = new_client("a@example.com")
    mine, other = new_batch(client, make_zip), new_batch(client, make_zip)
    rng = np.random.default_rng(1)
    vectors = rng.normal(size=(5, 768))
    # 60 near-copies of my vectors in another batch: every true nearest neighbour,
    # globally, belongs to the wrong batch.
    crowd = np.repeat(vectors, 12, axis=0) + rng.normal(scale=1e-3, size=(60, 768))

    with Session(get_engine()) as session:
        ids = add_embeddings(session, mine, vectors)
        add_embeddings(session, other, crowd)
        session.execute(text("SET LOCAL enable_seqscan = off"))  # force the HNSW index
        found = neighbour_candidates(session, mine, k=2, ef_search=2)

    assert set(found) == brute_force(ids, vectors, 2)


def test_query_uses_the_hnsw_index(new_client: NewClient, make_zip: ZipBuilder) -> None:
    batch_id = new_batch(new_client("a@example.com"), make_zip)

    with Session(get_engine()) as session:
        add_embeddings(session, batch_id, np.random.default_rng(2).normal(size=(3, 768)))
        session.execute(text("SET LOCAL enable_seqscan = off"))
        plan = "\n".join(
            row[0]
            for row in session.execute(
                text("EXPLAIN " + str(_NEIGHBOURS_SQL)), {"batch_id": batch_id, "k": 2}
            )
        )

    assert "ix_submission_embeddings_vector_hnsw" in plan


def test_batch_without_embeddings(new_client: NewClient, make_zip: ZipBuilder) -> None:
    batch_id = new_batch(new_client("a@example.com"), make_zip)

    with Session(get_engine()) as session:
        assert neighbour_candidates(session, batch_id, k=5, ef_search=100) == []
