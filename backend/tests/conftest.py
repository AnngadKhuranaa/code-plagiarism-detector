"""Shared fixtures.

Database tests run against a separate "<name>_test" database on the configured
PostgreSQL server, built by the real migrations. They are skipped if the server
is unreachable. Nothing here touches the development database.
"""

import os
from collections.abc import Callable, Iterator
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from core.config import Settings, get_settings
from core.db import Base, get_engine
from tests.fakes import FakeEmbedder

BACKEND = Path(__file__).resolve().parents[1]

# Tests use the code defaults, never a developer's local .env.
Settings.model_config["env_file"] = None
get_settings.cache_clear()

ZipBuilder = Callable[[dict[str, str | bytes]], bytes]


@pytest.fixture
def make_zip() -> ZipBuilder:
    def build(entries: dict[str, str | bytes]) -> bytes:
        buffer = BytesIO()
        with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
            for name, content in entries.items():
                archive.writestr(name, content)
        return buffer.getvalue()

    return build


@pytest.fixture(scope="session")
def test_database() -> Iterator[str]:
    base = make_url(get_settings().database_url)
    url = base.set(database=f"{base.database}_test")
    admin = create_engine(base, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
    try:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    except OperationalError:
        pytest.skip("PostgreSQL is not reachable (start it with docker compose)")
    finally:
        admin.dispose()

    rendered = url.render_as_string(hide_password=False)
    previous = os.environ.get("DOPPEL_DATABASE_URL")
    os.environ["DOPPEL_DATABASE_URL"] = rendered
    get_settings.cache_clear()
    get_engine.cache_clear()
    command.upgrade(Config(BACKEND / "alembic.ini"), "head")
    yield rendered
    get_engine().dispose()
    if previous is None:
        del os.environ["DOPPEL_DATABASE_URL"]
    else:
        os.environ["DOPPEL_DATABASE_URL"] = previous
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch: pytest.MonkeyPatch) -> FakeEmbedder:
    """Never load the real model in tests (see test_unixcoder.py for that)."""
    embedder = FakeEmbedder()
    monkeypatch.setattr("jobs.pipeline.get_embedder", lambda settings: embedder)
    return embedder


@pytest.fixture
def settings_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    monkeypatch.setenv("DOPPEL_JWT_SECRET", "test-secret-" + "x" * 40)
    monkeypatch.setenv("DOPPEL_BCRYPT_ROUNDS", "4")
    monkeypatch.setenv("DOPPEL_UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("DOPPEL_COOKIE_SECURE", "false")
    monkeypatch.setenv("DOPPEL_SSE_POLL_SECONDS", "0.01")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def db(test_database: str, settings_env: None) -> Iterator[None]:
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with get_engine().begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def enqueued(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Capture enqueued batch ids instead of talking to Redis."""
    ids: list[int] = []
    monkeypatch.setattr("app.routes.batches.enqueue_batch", ids.append)
    return ids


@pytest.fixture
def new_client(db: None, enqueued: list[int]) -> Iterator[Callable[[str], TestClient]]:
    """A factory for clients logged in as distinct instructors."""
    from app.main import app

    clients: list[TestClient] = []

    def login(email: str) -> TestClient:
        client = TestClient(app)
        clients.append(client)
        response = client.post(
            "/api/auth/register",
            json={"name": "Instructor", "email": email, "password": "correct horse battery"},
        )
        assert response.status_code == 201, response.text
        return client

    yield login
    for client in clients:
        client.close()
