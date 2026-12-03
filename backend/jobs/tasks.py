"""Celery tasks."""

from jobs.celery_app import celery_app


@celery_app.task(name="jobs.ping")  # type: ignore[untyped-decorator]
def ping() -> str:
    """Smoke-test task proving the worker and Redis are wired up."""
    return "pong"
