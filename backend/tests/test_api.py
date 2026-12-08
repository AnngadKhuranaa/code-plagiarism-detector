"""Auth, ownership, upload, pipeline and progress stream, against real PostgreSQL."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.db import get_engine
from core.models import Batch, BatchStatus, Submission, SubmissionFile, User
from jobs.pipeline import run_pipeline
from tests.conftest import BACKEND, ZipBuilder

NewClient = Callable[[str], TestClient]


def make_assignment(
    client: TestClient, language: str = "PYTHON", starter_code: str | None = None
) -> tuple[int, int]:
    course = client.post("/api/courses", json={"name": "DSA", "code": "CS1", "term": "Fall"})
    assert course.status_code == 201, course.text
    course_id = course.json()["id"]
    assignment = client.post(
        f"/api/courses/{course_id}/assignments",
        json={"title": "Lab 1", "language": language, "starter_code": starter_code},
    )
    assert assignment.status_code == 201, assignment.text
    return course_id, assignment.json()["id"]


def upload(client: TestClient, assignment_id: int, data: bytes) -> int:
    response = client.post(
        f"/api/assignments/{assignment_id}/batches", files={"file": ("../../x.zip", data)}
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "QUEUED"
    return int(response.json()["id"])


def count(model: type[Submission] | type[SubmissionFile]) -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


def test_migrations_match_models(test_database: str) -> None:
    command.check(Config(BACKEND / "alembic.ini"))


def test_auth_flow(new_client: NewClient) -> None:
    client = new_client("Prof@Example.com")
    cookie = client.cookies.get(get_settings().cookie_name)
    assert cookie
    assert client.get("/api/auth/me").json()["email"] == "prof@example.com"

    with Session(get_engine()) as session:
        stored = session.scalars(select(User.password_hash)).one()
    assert stored.startswith("$2b$")

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    wrong = {"email": "prof@example.com", "password": "wrong password!"}
    assert client.post("/api/auth/login", json=wrong).status_code == 401
    unknown = {"email": "nobody@example.com", "password": "wrong password!"}
    assert client.post("/api/auth/login", json=unknown).status_code == 401

    right = {"email": "PROF@example.com", "password": "correct horse battery"}
    login = client.post("/api/auth/login", json=right)
    assert login.status_code == 200
    assert "httponly" in login.headers["set-cookie"].lower()
    assert client.get("/api/auth/me").status_code == 200


def test_registration_rules(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    body = {"name": "A", "email": "A@example.com", "password": "correct horse battery"}
    assert client.post("/api/auth/register", json=body).status_code == 409
    for password in ("short", "x" * 73):
        bad = {**body, "email": "b@example.com", "password": password}
        assert client.post("/api/auth/register", json=bad).status_code == 422
    admin = {**body, "email": "c@example.com", "role": "ADMIN"}
    assert client.post("/api/auth/register", json=admin).status_code == 422


def test_forged_cookie_rejected(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    client.cookies.clear()
    client.cookies.set(get_settings().cookie_name, "not.a.token")
    assert client.get("/api/courses").status_code == 401


def test_course_and_assignment_crud(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    course_id, assignment_id = make_assignment(client)

    assert [c["id"] for c in client.get("/api/courses").json()] == [course_id]
    detail = client.get(f"/api/courses/{course_id}").json()
    assert [a["id"] for a in detail["assignments"]] == [assignment_id]

    url = f"/api/assignments/{assignment_id}"
    patch = {"starter_code": "def f(): pass", "thresholds": {"flag_threshold": 0.6}}
    assert client.patch(url, json=patch).status_code == 200
    renamed = client.patch(url, json={"title": "Lab one"}).json()
    assert renamed["starter_code"] == "def f(): pass"
    assert renamed["thresholds"] == {"flag_threshold": 0.6}
    cleared = client.patch(url, json={"starter_code": None, "thresholds": None}).json()
    assert cleared["starter_code"] is None and cleared["thresholds"] is None

    for bad in ({"title": None}, {"thresholds": {"flag_threshold": 2}}, {"starter_code": "\x00"}):
        assert client.patch(url, json=bad).status_code == 422
    java = {"title": "J", "language": "JAVA"}
    assert client.post(f"/api/courses/{course_id}/assignments", json=java).status_code == 422


def test_other_instructors_get_404(new_client: NewClient, make_zip: ZipBuilder) -> None:
    owner, intruder = new_client("a@example.com"), new_client("b@example.com")
    course_id, assignment_id = make_assignment(owner)
    batch_id = upload(owner, assignment_id, make_zip({"a.py": "x = 1"}))

    assert intruder.get("/api/courses").json() == []
    new = {"title": "T", "language": "CPP"}
    responses = [
        intruder.get(f"/api/courses/{course_id}"),
        intruder.post(f"/api/courses/{course_id}/assignments", json=new),
        intruder.get(f"/api/assignments/{assignment_id}"),
        intruder.patch(f"/api/assignments/{assignment_id}", json={"title": "mine"}),
        intruder.post(f"/api/assignments/{assignment_id}/batches", files={"file": ("a.zip", b"")}),
        intruder.get(f"/api/assignments/{assignment_id}/batches"),
        intruder.get(f"/api/batches/{batch_id}"),
        intruder.get(f"/api/batches/{batch_id}/events"),
    ]
    assert [r.status_code for r in responses] == [404] * len(responses)


def test_upload_is_stored_and_enqueued(
    new_client: NewClient, enqueued: list[int], make_zip: ZipBuilder
) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    data = make_zip({"a.py": "x = 1"})

    batch_id = upload(client, assignment_id, data)

    assert enqueued == [batch_id]
    stored = list(get_settings().upload_dir.rglob("*.zip"))
    assert [p.read_bytes() for p in stored] == [data]


def test_batches_are_listed_newest_first(
    new_client: NewClient, enqueued: list[int], make_zip: ZipBuilder
) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    _, other_assignment = make_assignment(client)
    first = upload(client, assignment_id, make_zip({"a.py": "x = 1"}))
    second = upload(client, assignment_id, make_zip({"b.py": "y = 2"}))
    upload(client, other_assignment, make_zip({"c.py": "z = 3"}))

    listed = client.get(f"/api/assignments/{assignment_id}/batches").json()

    assert [b["id"] for b in listed] == [second, first]
    assert client.get(f"/api/assignments/{other_assignment}/batches").json()[0]["id"] != first


def test_upload_rejections(
    new_client: NewClient, enqueued: list[int], monkeypatch: pytest.MonkeyPatch
) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    url = f"/api/assignments/{assignment_id}/batches"

    assert client.post(url, files={"file": ("a.zip", b"nope")}).status_code == 400

    monkeypatch.setenv("DOPPEL_MAX_ZIP_BYTES", "1000")
    monkeypatch.setenv("DOPPEL_UPLOAD_OVERHEAD_BYTES", "1000")
    get_settings.cache_clear()
    # Over the file limit but within the body limit, then over the body limit.
    for size in (1500, 5000):
        assert client.post(url, files={"file": ("a.zip", b"0" * size)}).status_code == 413
    # Chunked upload with no Content-Length.
    chunked = client.post(
        url,
        content=iter([b"--b\r\n", b"0" * 5000]),
        headers={"content-type": "multipart/form-data; boundary=b"},
    )
    assert chunked.status_code == 413
    assert enqueued == []


def test_queue_outage_marks_batch_failed(
    new_client: NewClient, monkeypatch: pytest.MonkeyPatch, make_zip: ZipBuilder
) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)

    def broken(batch_id: int) -> None:
        raise ConnectionError("redis down")

    monkeypatch.setattr("app.routes.batches.enqueue_batch", broken)
    response = client.post(
        f"/api/assignments/{assignment_id}/batches",
        files={"file": ("a.zip", make_zip({"a.py": "x = 1"}))},
    )

    assert response.status_code == 503
    assert client.get("/api/batches/1").json()["status"] == "FAILED"


def test_extract_stage_is_idempotent(new_client: NewClient, make_zip: ZipBuilder) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    data = make_zip({"alice/a.py": "x = 1", "bob/b.py": "y = 2", "bob/b.txt": "n"})
    batch_id = upload(client, assignment_id, data)

    for _attempt in range(2):
        run_pipeline(batch_id)
        batch = client.get(f"/api/batches/{batch_id}").json()
        assert batch["status"] == "DONE"
        assert batch["progress"] == 100
        assert batch["finished_at"]
        assert batch["submission_count"] == 2
        assert [s["path"] for s in batch["skipped_files"]] == ["bob/b.txt"]
        assert (count(Submission), count(SubmissionFile)) == (2, 2)


@pytest.mark.parametrize(
    ("entries", "error", "skipped"),
    [
        ({"../evil.py": "x = 1"}, "path traversal", 0),
        ({"alice/a.txt": "x"}, "No PYTHON source files", 1),
    ],
)
def test_bad_archive_fails_batch(
    new_client: NewClient,
    make_zip: ZipBuilder,
    entries: dict[str, str | bytes],
    error: str,
    skipped: int,
) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    batch_id = upload(client, assignment_id, make_zip(entries))

    run_pipeline(batch_id)

    batch = client.get(f"/api/batches/{batch_id}").json()
    assert batch["status"] == "FAILED"
    assert error in batch["error"]
    assert batch["finished_at"]
    assert len(batch["skipped_files"]) == skipped
    assert count(Submission) == 0


def test_unexpected_error_is_not_leaked(new_client: NewClient, make_zip: ZipBuilder) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    batch_id = upload(client, assignment_id, make_zip({"a.py": "x = 1"}))
    stored: list[Path] = list(get_settings().upload_dir.rglob("*.zip"))
    stored[0].unlink()

    with pytest.raises(FileNotFoundError):
        run_pipeline(batch_id)

    batch = client.get(f"/api/batches/{batch_id}").json()
    assert batch["error"] == "Internal error while processing the batch"


def parse_events(body: str) -> list[tuple[str, dict[str, object]]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.split("\n") if not line.startswith(":"))
        if lines:
            events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_events_stream_follows_changes(
    new_client: NewClient, make_zip: ZipBuilder, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    batch_id = upload(client, assignment_id, make_zip({"a.py": "x = 1"}))

    from app.routes import batches

    real_read = batches._read_progress
    polls = 0

    def advancing_read(batch: int, user: int) -> object:
        nonlocal polls
        polls += 1
        if polls == 3:  # the "worker" finishes while the stream is open
            with Session(get_engine()) as session:
                row = session.get_one(Batch, batch)
                row.status, row.progress = BatchStatus.DONE, 100
                session.commit()
        return real_read(batch, user)

    monkeypatch.setattr(batches, "_read_progress", advancing_read)
    response = client.get(f"/api/batches/{batch_id}/events")

    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_events(response.text)
    assert [name for name, _ in events] == ["progress", "progress", "end"]
    assert [data.get("status") for _, data in events[:2]] == ["QUEUED", "DONE"]


def test_events_stream_closes_at_max_age(
    new_client: NewClient, make_zip: ZipBuilder, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = new_client("a@example.com")
    _, assignment_id = make_assignment(client)
    batch_id = upload(client, assignment_id, make_zip({"a.py": "x = 1"}))
    monkeypatch.setenv("DOPPEL_SSE_MAX_SECONDS", "0.05")
    get_settings.cache_clear()

    events = parse_events(client.get(f"/api/batches/{batch_id}/events").text)

    assert [name for name, _ in events] == ["progress"]
