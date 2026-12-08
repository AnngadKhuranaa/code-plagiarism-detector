from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from core.db import get_engine
from core.models import EvalRun
from tests.test_api import NewClient


def test_latest_eval_run(new_client: NewClient) -> None:
    client = new_client("a@example.com")
    assert client.get("/api/eval/latest").status_code == 404

    with Session(get_engine()) as session:
        for n in (1, 2):
            session.add(
                EvalRun(dataset={"n": n}, metrics={}, fusion={"threshold": 0.5}, report=f"#{n}")
            )
        session.commit()

    latest = client.get("/api/eval/latest")
    assert latest.status_code == 200
    assert latest.json()["report"] == "#2" and latest.json()["dataset"] == {"n": 2}


def test_latest_eval_run_needs_login(new_client: NewClient) -> None:
    new_client("a@example.com")
    from app.main import app

    assert TestClient(app).get("/api/eval/latest").status_code == 401
