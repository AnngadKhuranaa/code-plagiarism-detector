"""Celery application, using Redis as broker and result backend."""

from celery import Celery

from core.config import get_settings

redis_url = get_settings().redis_url

celery_app = Celery("doppel", broker=redis_url, backend=redis_url, include=["jobs.tasks"])
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
)
