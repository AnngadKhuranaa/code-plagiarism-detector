"""The demo seed (SPEC 12): creates the demo data once, never twice."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.db import get_engine
from core.models import Assignment, Batch, Course, Language, User
from scripts.seed import EMAIL, seed


def test_seed_creates_demo_data_once(db: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOPPEL_SEED_PASSWORD", "demo-password-123")
    with Session(get_engine()) as session:
        batches, password = seed(session)
    assert len(batches) == 2 and password == "demo-password-123"

    with Session(get_engine()) as session:
        again, second_password = seed(session)
        assert again == [] and second_password is None
        assert session.scalar(select(func.count()).select_from(User)) == 1
        assert session.scalar(select(func.count()).select_from(Course)) == 1
        assert session.scalar(select(func.count()).select_from(Batch)) == 2
        assignments = session.scalars(select(Assignment)).all()
        assert {a.language for a in assignments} == {Language.CPP, Language.PYTHON}
        assert all(a.starter_code for a in assignments)
        assert session.scalar(select(User.email)) == EMAIL


def test_seed_user_can_log_in(new_client, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setenv("DOPPEL_SEED_PASSWORD", "demo-password-123")
    with Session(get_engine()) as session:
        seed(session)
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login", json={"email": EMAIL, "password": "demo-password-123"}
        )
        assert login.status_code == 200
        assert len(client.get("/api/courses").json()) == 1
