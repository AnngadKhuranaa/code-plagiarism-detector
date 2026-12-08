"""Parse, fingerprint and compare stages against real PostgreSQL."""

from collections import defaultdict
from itertools import combinations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.db import get_engine
from core.models import (
    AstProfile,
    Cluster,
    Fingerprint,
    PairResult,
    Submission,
    SubmissionEmbedding,
    SubmissionFile,
)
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


def results(session: Session) -> dict[tuple[str, str], PairResult]:
    keys = dict(session.execute(select(Submission.id, Submission.student_key)).all())
    return {(keys[p.sub_a], keys[p.sub_b]): p for p in session.scalars(select(PairResult)).all()}


def pairs(session: Session) -> dict[tuple[str, str], float]:
    """Winnow score of every pair that shares substantial copied text."""
    return {key: p.winnow_score for key, p in results(session).items() if p.winnow_score >= 0.5}


def test_pipeline_finds_copies_and_ignores_starter_code(
    new_client: NewClient, make_zip: ZipBuilder
) -> None:
    client = new_client("a@example.com")
    batch_id = run_batch(client, make_zip, STARTER_PY)

    batch = client.get(f"/api/batches/{batch_id}").json()
    assert batch["status"] == "DONE"
    assert batch["progress"] == 100
    assert batch["finished_at"]
    # K = 10 neighbours each covers all 15 pairs of 6 students; only one shares fingerprints.
    assert batch["pairs"] == {
        "possible": 15,
        "checked": 15,
        "skipped": 0,
        "from_fingerprints": 1,
        "from_neighbours": 15,
    }
    assert batch["stage_message"].startswith("Done: 15 pairs checked")

    with Session(get_engine()) as session:
        assert pairs(session) == {("alice", "bob"): 1.0}
        result = results(session)[("alice", "bob")]
        assert result.ast_score == 1.0
        assert result.embed_score is not None and result.embed_score > 0.9
        assert result.final_score == pytest.approx(1.0, abs=1e-3)
        assert result.flagged
        # The renamed copy matches as one whole-file block found by both detectors.
        assert result.matched_regions == [
            {
                "file_a": "grades.py",
                "lines_a": [1, ORIGINAL_PY.count("\n")],
                "file_b": "main.py",
                "lines_b": [1, RENAMED_PY.count("\n")],
                "detector": "ast+winnow",
            }
        ]
        assert result.explanation.startswith("Flagged: overall score 1.00")
        assert "Strongest evidence: copied token sequences." in result.explanation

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
        assert session.scalars(select(SubmissionEmbedding.submission_id)).all()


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


# Ten statements of different shapes. Shuffling them leaves no run of k = 12 tokens in
# common, so winnowing cannot see the copy, but the fake embedder (a bag of words)
# sees the same code.
STATEMENTS = [
    "a = b + 1",
    "c = d * 2 - e",
    "f = g(h, 3)",
    "i = [j for j in range(4)]",
    "k = l[m] if n else 5",
    "o = {p: 6}",
    "q = r.s(t)",
    "u = not v or w",
    "x = (y, z, 7)",
    "aa = bb ** 8",
]
SHUFFLED = [STATEMENTS[i] for i in (5, 0, 8, 3, 9, 1, 6, 2, 7, 4)]


def test_neighbours_find_pairs_that_fingerprints_miss(
    new_client: NewClient, make_zip: ZipBuilder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DOPPEL_CANDIDATE_TOP_K_NEIGHBOURS", "1")
    get_settings.cache_clear()
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    files = {
        "alice/grades.py": ORIGINAL_PY,
        "carol/solution.py": UNRELATED_PY,
        "gina/calc.py": "\n".join(STATEMENTS) + "\n",
        "hugo/calc.py": "\n".join(SHUFFLED) + "\n",
    }
    batch_id = upload(client, assignment_id, make_zip(dict(files)))

    run_pipeline(batch_id)

    stats = client.get(f"/api/batches/{batch_id}").json()["pairs"]
    assert stats["possible"] == 6
    assert stats["from_fingerprints"] == 0
    assert stats["checked"] == stats["from_neighbours"] < 6
    with Session(get_engine()) as session:
        found = results(session)[("gina", "hugo")]
        assert found.winnow_score < 0.5
        assert found.embed_score is not None and found.embed_score > 0.9
        assert found.ast_score is not None


def test_flags_clusters_and_threshold_override(
    new_client: NewClient, make_zip: ZipBuilder, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Judge on fingerprints and structure only, so the fake embedder cannot flag.
    monkeypatch.setenv("DOPPEL_FUSION_WEIGHT_EMBED", "0")
    get_settings.cache_clear()
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client, starter_code=STARTER_PY)
    files = {
        "alice/grades.py": ORIGINAL_PY,
        "bob/main.py": RENAMED_PY,
        "carl/copy.py": RENAMED_PY.replace("# Lab 3 - my own work", "# mine"),
        "carol/solution.py": UNRELATED_PY,
        "dave/rotate.py": STARTER_STUDENT_A,
    }
    batch_id = upload(client, assignment_id, make_zip(dict(files)))
    run_pipeline(batch_id)

    with Session(get_engine()) as session:
        keys = dict(session.execute(select(Submission.id, Submission.student_key)).all())
        flagged = {pair for pair, p in results(session).items() if p.flagged}
        assert flagged == {("alice", "bob"), ("alice", "carl"), ("bob", "carl")}
        assert all(p.explanation for p in results(session).values())
        clusters = session.scalars(select(Cluster)).all()
        assert [sorted(keys[m] for m in c.member_ids) for c in clusters] == [
            ["alice", "bob", "carl"]
        ]
        assert clusters[0].max_score == pytest.approx(1.0, abs=1e-3)

    # A per-assignment threshold above every score flags nothing; re-running replaces results.
    url = f"/api/assignments/{assignment_id}"
    assert client.patch(url, json={"thresholds": {"flag_threshold": 1.0}}).status_code == 200
    monkeypatch.setenv("DOPPEL_FUSION_WEIGHT_WINNOW", "0.99")
    monkeypatch.setenv("DOPPEL_FUSION_WEIGHT_AST", "0.99")
    get_settings.cache_clear()
    run_pipeline(batch_id)

    with Session(get_engine()) as session:
        assert not any(p.flagged for p in results(session).values())
        assert session.scalars(select(Cluster)).all() == []
    batch = client.get(f"/api/batches/{batch_id}").json()
    assert batch["status"] == "DONE"
    assert batch["stage_message"] == "Done: 10 pairs checked, 0 flagged, 0 clusters"
