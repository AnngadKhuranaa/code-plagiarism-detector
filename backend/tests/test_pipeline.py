"""Parse, fingerprint and compare stages against real PostgreSQL."""

from collections import defaultdict
from itertools import combinations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db import get_engine
from core.models import AstProfile, Fingerprint, PairResult, Submission, SubmissionFile
from jobs.candidates import CandidatePair, fingerprint_candidates
from jobs.pipeline import run_pipeline
from tests.conftest import ZipBuilder
from tests.samples import (
    ORIGINAL_PY,
    RENAMED_PY,
    STARTER_PY,
    STARTER_STUDENT_A,
    STARTER_STUDENT_B,
    UNRELATED_PY,
)
from tests.test_api import NewClient, make_assignment, upload

BATCH = {
    "alice/grades.py": ORIGINAL_PY,
    "bob/main.py": RENAMED_PY,
    "carol/solution.py": UNRELATED_PY,
    "dave/rotate.py": STARTER_STUDENT_A,
    "erin/rotate.py": STARTER_STUDENT_B,
    "frank/broken.py": "def f(:\n    return 1\n",
}


def run_batch(client: TestClient, make_zip: ZipBuilder, starter: str | None) -> int:
    _, assignment_id = make_assignment(client, starter_code=starter)
    batch_id = upload(client, assignment_id, make_zip(dict(BATCH)))
    run_pipeline(batch_id)
    return batch_id


def pairs(session: Session) -> dict[tuple[str, str], float]:
    keys = dict(session.execute(select(Submission.id, Submission.student_key)).all())
    return {
        (keys[p.sub_a], keys[p.sub_b]): p.winnow_score
        for p in session.scalars(select(PairResult)).all()
    }


def test_pipeline_finds_copies_and_ignores_starter_code(
    new_client: NewClient, make_zip: ZipBuilder
) -> None:
    client = new_client("a@example.com")
    batch_id = run_batch(client, make_zip, STARTER_PY)

    batch = client.get(f"/api/batches/{batch_id}").json()
    assert batch["status"] == "COMPARING"
    assert batch["progress"] == 90
    assert "1 candidate pairs of 15 possible (14 skipped)" in batch["stage_message"]

    with Session(get_engine()) as session:
        assert pairs(session) == {("alice", "bob"): 1.0}
        result = session.scalars(select(PairResult)).one()
        assert result.ast_score == 1.0
        assert result.embed_score is None and result.final_score is None
        assert not result.flagged
        # The renamed copy matches as one whole-file region (its line 1 is a comment).
        assert result.matched_regions == [
            {
                "file_a": "grades.py",
                "lines_a": [1, ORIGINAL_PY.count("\n")],
                "file_b": "main.py",
                "lines_b": [1, RENAMED_PY.count("\n")],
                "detector": "ast",
            }
        ]

        profiles = session.scalars(select(AstProfile)).all()
        assert len(profiles) == len(BATCH)
        for stored in profiles:
            assert sum(stored.subtree_hashes.values()) == sum(
                len(places) for places in stored.subtree_locations.values()
            )

        parsed = dict(session.execute(select(Submission.student_key, Submission.parse_ok)).all())
        assert parsed == {key.split("/")[0]: key != "frank/broken.py" for key in BATCH}
        broken = session.scalars(select(Submission).where(Submission.student_key == "frank")).one()
        assert broken.parse_errors and broken.parse_errors.startswith("broken.py: line 1")


def test_starter_pair_is_a_candidate_without_exclusion(
    new_client: NewClient, make_zip: ZipBuilder
) -> None:
    run_batch(new_client("a@example.com"), make_zip, starter=None)

    with Session(get_engine()) as session:
        assert set(pairs(session)) == {("alice", "bob"), ("dave", "erin")}


def test_fingerprint_rows_point_at_real_lines(new_client: NewClient, make_zip: ZipBuilder) -> None:
    run_batch(new_client("a@example.com"), make_zip, STARTER_PY)

    with Session(get_engine()) as session:
        rows = session.execute(
            select(Fingerprint, SubmissionFile).join(
                SubmissionFile, Fingerprint.file_id == SubmissionFile.id
            )
        ).all()
        assert rows
        for fingerprint, file in rows:
            assert fingerprint.submission_id == file.submission_id
            assert 1 <= fingerprint.start_line <= fingerprint.end_line
            assert fingerprint.end_line <= len(file.content.split("\n"))


def test_candidate_query_matches_brute_force(new_client: NewClient, make_zip: ZipBuilder) -> None:
    batch_id = run_batch(new_client("a@example.com"), make_zip, starter=None)

    with Session(get_engine()) as session:
        by_submission: dict[int, set[int]] = defaultdict(set)
        for submission_id, value in session.execute(
            select(Fingerprint.submission_id, Fingerprint.hash)
        ):
            by_submission[submission_id].add(value)
        for minimum in (1, 2, 5):
            expected = [
                CandidatePair(a, b, len(by_submission[a] & by_submission[b]),
                              len(by_submission[a]), len(by_submission[b]))
                for a, b in combinations(sorted(by_submission), 2)
                if len(by_submission[a] & by_submission[b]) >= minimum
            ]  # fmt: skip
            assert fingerprint_candidates(session, batch_id, minimum) == expected


def test_rerun_replaces_results(new_client: NewClient, make_zip: ZipBuilder) -> None:
    batch_id = run_batch(new_client("a@example.com"), make_zip, STARTER_PY)

    def snapshot() -> tuple[int, int, dict[tuple[str, str], float]]:
        with Session(get_engine()) as session:
            return (
                len(session.scalars(select(Submission.id)).all()),
                len(session.scalars(select(Fingerprint.id)).all()),
                pairs(session),
            )

    first = snapshot()
    run_pipeline(batch_id)

    assert snapshot() == first
