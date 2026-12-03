"""FastAPI entry point."""

from fastapi import FastAPI

app = FastAPI(title="Doppel API")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness check; deliberately does not touch Postgres or Redis."""
    return {"status": "ok"}
