from celery import Celery

from app.config import get_settings


settings = get_settings()
celery_app = Celery(
    "inspectra",
    broker=settings.effective_celery_broker_url,
    backend=settings.effective_celery_result_backend,
    include=["tasks.sync_tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=True,
)
