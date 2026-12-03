"""Celery tasks."""

from jobs.celery_app import celery_app
from jobs.pipeline import run_pipeline


@celery_app.task(name="jobs.ping")  # type: ignore[untyped-decorator]
def ping() -> str:
    """Smoke-test task proving the worker and Redis are wired up."""
    return "pong"


# acks_late: if the whole worker goes down mid-batch, Redis redelivers the task later,
# which is safe because the pipeline is idempotent.
@celery_app.task(name="jobs.process_batch", acks_late=True)  # type: ignore[untyped-decorator]
def process_batch(batch_id: int) -> None:
    run_pipeline(batch_id)
