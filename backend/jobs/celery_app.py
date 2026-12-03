"""Celery application, using Redis as broker and result backend."""

from celery import Celery

from core.config import get_settings

settings = get_settings()
redis_url = settings.redis_url

celery_app = Celery("doppel", broker=redis_url, backend=redis_url, include=["jobs.tasks"])
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
    task_time_limit=settings.task_time_limit_seconds,
    # Fail an upload request quickly when Redis is down instead of hanging.
    task_publish_retry_policy={"max_retries": settings.publish_max_retries},
)
