"""Results routes (SPEC 9): filters, pagination, detail, review, clusters, stats, CSV, delete.

Rows are inserted directly so scores and states are exact; the last test runs the
real pipeline on a sample batch to check the routes against genuine output.
"""

import csv
import io
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.db import get_engine
from core.models import (
    Batch,
    BatchStatus,
    Cluster,
    Fingerprint,
    Language,
    PairResult,
    Submission,
    SubmissionFile,
)
from core.storage import get_storage
from jobs.pipeline import run_pipeline
from tests.test_api import NewClient, make_assignment, upload

SAMPLES = Path(__file__).resolve().parents[2] / "samples"

# (a, b, winnow, ast, embed, final, flagged)
PAIRS = [
    ("ann", "bob", 0.95, 0.90, 0.99, 0.97, True),
    ("ann", "cy", 0.60, 0.55, 0.80, 0.60, True),
    ("bob", "cy", 0.10, 0.20, 0.70, 0.15, False),
    ("dee", "eve", 0.02, None, None, None, False),  # compared by the early stages only
    ("cy", "dee", 0.30, 0.30, 0.50, 1.0, False),  # a score of exactly 1.0 belongs in the last bin
]


@dataclass
class Seeded:
    batch_id: int
    assignment_id: int
    subs: dict[str, int]
    pairs: dict[tuple[str, str], int]


def seed_batch(client: TestClient) -> Seeded:
    _, assignment_id = make_assignment(client)
    batch_id = upload(client, assignment_id, b"PK\x05\x06" + b"\x00" * 18)  # an empty zip
    with Session(get_engine()) as session:
        batch = session.get_one(Batch, batch_id)
        batch.status, batch.progress = BatchStatus.DONE, 100
        batch.pairs_possible, batch.pairs_checked = 10, 5
        batch.pairs_from_fingerprints, batch.pairs_from_neighbours = 4, 2
        subs: dict[str, Submission] = {}
        for key in ("ann", "bob", "cy", "dee", "eve", "=cmd|' /C calc'!A0"):
            sub = Submission(
                batch_id=batch_id, student_key=key, file_count=1, loc=3, content_hash=key[:8]
            )
            sub.files = [
                SubmissionFile(
                    path=f"{key}/main.py", content=f"print('{key}')\n", lang=Language.PYTHON
                )
            ]
            session.add(sub)
            subs[key] = sub
        session.flush()
        ids = {key: sub.id for key, sub in subs.items()}
        pairs: dict[tuple[str, str], PairResult] = {}
        for a, b, winnow, ast, embed, final, flagged in PAIRS:
            lo, hi = sorted((ids[a], ids[b]))
            pair = PairResult(
                batch_id=batch_id, sub_a=lo, sub_b=hi, winnow_score=winnow, ast_score=ast,
                embed_score=embed, final_score=final, flagged=flagged,
                matched_regions=[{
                    "file_a": f"{a}/main.py", "lines_a": [1, 2],
                    "file_b": f"{b}/main.py", "lines_b": [3, 4], "detector": "ast+winnow",
                }],
                explanation=f"{a} and {b} look alike",
            )  # fmt: skip
            session.add(pair)
            pairs[(a, b)] = pair
        session.add(
            Cluster(
                batch_id=batch_id, member_ids=[ids["ann"], ids["bob"], ids["cy"]], max_score=0.97
            )
        )
        session.commit()
        return Seeded(batch_id, assignment_id, ids, {k: p.id for k, p in pairs.items()})


def test_pairs_default_sort_and_names(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    page = client.get(f"/api/batches/{s.batch_id}/pairs").json()
    assert page["total"] == 5
    finals = [item["scores"]["final"] for item in page["items"]]
    assert finals == [1.0, 0.97, 0.6, 0.15, None]  # best first, unscored last
    top = page["items"][1]
    assert (top["student_a"], top["student_b"]) == ("ann", "bob")
    assert top["scores"] == {"winnow": 0.95, "ast": 0.9, "embed": 0.99, "final": 0.97}


def test_pairs_filters_sorting_and_pagination(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    url = f"/api/batches/{s.batch_id}/pairs"

    def ids(**params: object) -> list[int]:
        response = client.get(url, params=params)  # type: ignore[arg-type]
        assert response.status_code == 200, response.text
        return [item["id"] for item in response.json()["items"]]

    p = s.pairs
    assert ids(flagged="true") == [p["ann", "bob"], p["ann", "cy"]]
    assert set(ids(flagged="false")) == {p["bob", "cy"], p["dee", "eve"], p["cy", "dee"]}
    assert ids(min_score=0.6) == [p["cy", "dee"], p["ann", "bob"], p["ann", "cy"]]
    assert ids(student="dee", sort="winnow_score") == [p["dee", "eve"], p["cy", "dee"]]
    assert ids(sort="-winnow_score")[:2] == [p["ann", "bob"], p["ann", "cy"]]
    assert ids(sort="ast_score")[-1] == p["dee", "eve"]  # NULLs last in both directions
    assert ids(review_status="CONFIRMED") == []

    first = client.get(url, params={"limit": 2}).json()
    second = client.get(url, params={"limit": 2, "offset": 2}).json()
    assert (first["total"], first["limit"], len(first["items"])) == (5, 2, 2)
    assert {i["id"] for i in first["items"]}.isdisjoint(i["id"] for i in second["items"])
    capped = client.get(url, params={"limit": 10_000}).json()
    assert capped["limit"] == get_settings().pairs_max_page_size

    for bad in ({"sort": "name"}, {"min_score": 2}, {"limit": 0}, {"offset": -1}):
        assert client.get(url, params=bad).status_code == 422


def test_pair_detail(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    detail = client.get(f"/api/pairs/{s.pairs['ann', 'bob']}").json()
    assert detail["course_code"] == "CS1" and detail["assignment_title"] == "Lab 1"
    assert {detail["a"]["student_key"], detail["b"]["student_key"]} == {"ann", "bob"}
    assert detail["a"]["files"][0]["content"].startswith("print(")
    assert detail["regions"][0]["detector"] == "ast+winnow"
    assert detail["explanation"] == "ann and bob look alike"
    assert detail["review_status"] == "UNREVIEWED"
    assert client.get("/api/pairs/99999").status_code == 404


def test_review_patch(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    url = f"/api/pairs/{s.pairs['ann', 'bob']}/review"
    me = client.get("/api/auth/me").json()["id"]

    done = client.patch(url, json={"status": "CONFIRMED", "note": "  same bug in both  "})
    assert done.status_code == 200, done.text
    assert done.json()["review_status"] == "CONFIRMED"
    assert done.json()["review_note"] == "same bug in both"
    detail = client.get(f"/api/pairs/{s.pairs['ann', 'bob']}").json()
    assert detail["reviewed_by"] == me

    reset = client.patch(url, json={"status": "UNREVIEWED"}).json()
    assert reset["review_note"] is None
    assert client.get(f"/api/pairs/{s.pairs['ann', 'bob']}").json()["reviewed_by"] is None

    too_long = "x" * (get_settings().max_review_note_chars + 1)
    bad_bodies = [
        {"status": "MAYBE"},
        {"note": "hi"},
        {"status": "CLEARED", "note": too_long},
        {"status": "CLEARED", "note": "a\x00b"},
        {"status": "CLEARED", "who": 1},
    ]
    for bad in bad_bodies:
        assert client.patch(url, json=bad).status_code == 422
    assert client.patch("/api/pairs/99999/review", json={"status": "CLEARED"}).status_code == 404


def test_clusters(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    (cluster,) = client.get(f"/api/batches/{s.batch_id}/clusters").json()
    assert cluster["size"] == 3 and cluster["max_score"] == 0.97
    assert [m["student_key"] for m in cluster["members"]] == ["ann", "bob", "cy"]
    # Only flagged pairs are edges: ann-bob and ann-cy, not the unflagged bob-cy.
    assert {e["pair_id"] for e in cluster["edges"]} == {s.pairs["ann", "bob"], s.pairs["ann", "cy"]}


def test_student_view(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    view = client.get(f"/api/batches/{s.batch_id}/students/cy").json()
    assert view["submission"]["student_key"] == "cy"
    assert view["cluster_id"] is not None
    assert [(p["student_a"], p["student_b"]) for p in view["pairs"]] == [
        ("cy", "dee"), ("ann", "cy"), ("bob", "cy"),
    ]  # fmt: skip
    lone = client.get(f"/api/batches/{s.batch_id}/students/eve").json()
    assert lone["cluster_id"] is None and len(lone["pairs"]) == 1
    assert client.get(f"/api/batches/{s.batch_id}/students/nobody").status_code == 404


def test_student_key_with_slash(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    batch_id = upload(client, assignment_id, b"PK\x05\x06" + b"\x00" * 18)
    with Session(get_engine()) as session:
        session.add(
            Submission(
                batch_id=batch_id, student_key="team/alice", file_count=0, loc=0, content_hash="h"
            )
        )
        session.commit()
    assert client.get(f"/api/batches/{batch_id}/students/team/alice").status_code == 200


def test_stats(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    client.patch(f"/api/pairs/{s.pairs['ann', 'cy']}/review", json={"status": "CLEARED"})
    stats = client.get(f"/api/batches/{s.batch_id}/stats").json()
    assert stats["submissions"] == 6 and stats["flagged"] == 2 and stats["clusters"] == 1
    assert stats["pairs"] == {
        "possible": 10, "checked": 5, "skipped": 5, "from_fingerprints": 4, "from_neighbours": 2,
    }  # fmt: skip
    assert stats["review"] == {"UNREVIEWED": 4, "CONFIRMED": 0, "CLEARED": 1}
    bins = stats["histogram"]
    assert len(bins) == get_settings().stats_histogram_bins
    assert sum(b["count"] for b in bins) == 4  # the unscored pair is not in the histogram
    assert bins[-1]["count"] == 2  # 0.97 and exactly 1.0
    assert bins[12]["count"] == 1  # 0.60 -> [0.60, 0.65)
    assert bins[3]["count"] == 1  # 0.15 -> [0.15, 0.20)


def test_csv_export(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    with Session(get_engine()) as session:
        session.get_one(Submission, s.subs["=cmd|' /C calc'!A0"])  # exists, so key is exportable
        pair = session.get_one(PairResult, s.pairs["dee", "eve"])
        pair.sub_b = s.subs["=cmd|' /C calc'!A0"]
        pair.review_note = '=HYPERLINK("http://evil")'
        session.commit()
    response = client.get(f"/api/batches/{s.batch_id}/export.csv")
    assert response.headers["content-type"].startswith("text/csv")
    assert f"doppel-batch-{s.batch_id}.csv" in response.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 5
    assert rows[0]["student_a"] == "cy" and rows[0]["final_score"] == "1.0"
    unscored = next(r for r in rows if r["ast_score"] == "")
    assert unscored["student_b"].startswith("'=")  # formulas are neutralised
    assert unscored["review_note"].startswith("'=")

    flagged = list(csv.DictReader(io.StringIO(
        client.get(f"/api/batches/{s.batch_id}/export.csv", params={"flagged": "true"}).text
    )))  # fmt: skip
    assert [r["student_a"] for r in flagged] == ["ann", "ann"]


def test_csv_streams_in_chunks(new_client: NewClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOPPEL_CSV_STREAM_CHUNK_ROWS", "2")
    get_settings.cache_clear()
    client = new_client("a@example.com")
    s = seed_batch(client)
    response = client.get(f"/api/batches/{s.batch_id}/export.csv")
    assert len(list(csv.reader(io.StringIO(response.text)))) == 6  # header + 5, none lost


def test_delete_batch_removes_code_and_results(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    s = seed_batch(client)
    with Session(get_engine()) as session:
        batch = session.get_one(Batch, s.batch_id)
        zip_key = batch.upload_path
        file_id = session.scalars(select(SubmissionFile.id)).first()
        assert file_id is not None
        session.add(
            Fingerprint(batch_id=s.batch_id, hash=1, submission_id=s.subs["ann"], file_id=file_id,
                        start_line=1, end_line=2)
        )  # fmt: skip
        session.commit()
    storage = get_storage()
    with storage.local_path(zip_key) as path:
        assert path.exists()

    assert client.delete(f"/api/batches/{s.batch_id}").status_code == 204

    with pytest.raises(FileNotFoundError), storage.local_path(zip_key):
        pass
    with Session(get_engine()) as session:
        for model in (Batch, Submission, SubmissionFile, PairResult, Cluster, Fingerprint):
            assert session.scalar(select(func.count()).select_from(model)) == 0, model
    assert client.get(f"/api/batches/{s.batch_id}").status_code == 404
    assert client.delete(f"/api/batches/{s.batch_id}").status_code == 404


def test_delete_keeps_other_batches(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    keep = seed_batch(client)
    gone = seed_batch(client)
    assert client.delete(f"/api/batches/{gone.batch_id}").status_code == 204
    assert client.get(f"/api/batches/{keep.batch_id}/pairs").json()["total"] == 5


ROUTES = [
    ("GET", "/api/batches/{batch}/pairs"),
    ("GET", "/api/batches/{batch}/clusters"),
    ("GET", "/api/batches/{batch}/students/ann"),
    ("GET", "/api/batches/{batch}/stats"),
    ("GET", "/api/batches/{batch}/export.csv"),
    ("DELETE", "/api/batches/{batch}"),
    ("GET", "/api/pairs/{pair}"),
    ("PATCH", "/api/pairs/{pair}/review"),
]


@pytest.mark.parametrize(("method", "template"), ROUTES)
def test_other_instructors_get_404_and_anonymous_401(
    new_client: NewClient, method: str, template: str
) -> None:
    owner = new_client("owner@example.com")
    s = seed_batch(owner)
    url = template.format(batch=s.batch_id, pair=s.pairs["ann", "bob"])
    body = {"status": "CONFIRMED"} if method == "PATCH" else None

    intruder = new_client("intruder@example.com")
    assert intruder.request(method, url, json=body).status_code == 404
    intruder.cookies.clear()
    assert intruder.request(method, url, json=body).status_code == 401

    with Session(get_engine()) as session:  # the intruder changed and deleted nothing
        assert session.scalar(select(func.count()).select_from(Batch)) == 1
        review = session.scalars(select(PairResult.review_status)).all()
        assert {r.value for r in review} == {"UNREVIEWED"}


def test_end_to_end_on_sample_batch(new_client: NewClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOPPEL_FUSION_WEIGHT_EMBED", "0")
    get_settings.cache_clear()
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(
        client, starter_code=(SAMPLES / "python" / "starter.py").read_text()
    )
    batch_id = upload(client, assignment_id, (SAMPLES / "python_lab3.zip").read_bytes())
    run_pipeline(batch_id)

    stats = client.get(f"/api/batches/{batch_id}/stats").json()
    assert stats["submissions"] == 21 and stats["flagged"] >= 1
    assert stats["pairs"]["skipped"] == stats["pairs"]["possible"] - stats["pairs"]["checked"]
    top = client.get(f"/api/batches/{batch_id}/pairs", params={"flagged": "true"}).json()["items"][
        0
    ]
    detail = client.get(f"/api/pairs/{top['id']}").json()
    assert detail["regions"] and detail["explanation"]
    assert detail["a"]["files"] and detail["b"]["files"]
    assert client.get(f"/api/batches/{batch_id}/clusters").json()
