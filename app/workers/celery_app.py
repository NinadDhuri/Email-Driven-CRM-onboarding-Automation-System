from celery import Celery

from app.core.config import get_settings


settings = get_settings()
celery_app = Celery(
    "crm_onboarding",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.update(
    task_default_queue="crm_onboarding",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.workers.tasks.process_ticket_task": {"queue": "ticket_processing"},
        "app.workers.tasks.send_notification_task": {"queue": "notifications"},
        "app.workers.tasks.monitor_sla_task": {"queue": "ops"},
    },
    beat_schedule={
        "monitor-sla": {
            "task": "app.workers.tasks.monitor_sla_task",
            "schedule": 300.0,
        }
    },
)
