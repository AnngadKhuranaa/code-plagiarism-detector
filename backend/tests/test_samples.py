"""Regression test on the sample batches in samples/ (see samples/README.md).

The fake embedder carries no meaning, so fusion here uses token and structure
evidence only; that is enough for the copies at levels L1 to L3.
"""

import json
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.db import get_engine
from core.models import Cluster, PairResult, Submission
from jobs.pipeline import run_pipeline
from tests.test_api import NewClient, upload

SAMPLES = Path(__file__).resolve().parents[2] / "samples"
TRUTH = json.loads((SAMPLES / "ground_truth.json").read_text())


@pytest.mark.parametrize("language", sorted(TRUTH))
def test_sample_batch(
    new_client: NewClient, monkeypatch: pytest.MonkeyPatch, language: str
) -> None:
    monkeypatch.setenv("DOPPEL_FUSION_WEIGHT_EMBED", "0")
    get_settings.cache_clear()
    spec = TRUTH[language]
    client = new_client("a@example.com")
    course = client.post("/api/courses", json={"name": "Lab", "code": "CS1", "term": "Fall"})
    assignment = client.post(
        f"/api/courses/{course.json()['id']}/assignments",
        json={
            "title": spec["zip"],
            "language": spec["language"],
            "starter_code": (SAMPLES / spec["starter"]).read_text(),
        },
    ).json()
    batch_id = upload(client, assignment["id"], (SAMPLES / spec["zip"]).read_bytes())

    run_pipeline(batch_id)

    batch = client.get(f"/api/batches/{batch_id}").json()
    assert batch["status"] == "DONE"
    assert batch["submission_count"] == spec["submissions"]
    with Session(get_engine()) as session:
        names = dict(session.execute(select(Submission.id, Submission.student_key)).all())
        flagged = {
            frozenset((names[p.sub_a], names[p.sub_b]))
            for p in session.scalars(select(PairResult).where(PairResult.flagged.is_(True)))
        }
        clusters = [
            {names[m] for m in c.member_ids} for c in session.scalars(select(Cluster)).all()
        ]
    planted = {frozenset((c["a"], c["b"])): c["level"] for c in spec["copies"]}
    easy = {pair for pair, level in planted.items() if level in ("L1", "L2", "L3")}

    assert easy <= flagged  # every L1-L3 copy, including both chains
    assert flagged <= set(planted)  # and no independent pair
    chain = {c["a"] for c in spec["copies"] if "chain" in c["how"]}
    chain |= {c["b"] for c in spec["copies"] if "chain" in c["how"] or "transitive" in c["how"]}
    assert any(chain <= cluster for cluster in clusters)
