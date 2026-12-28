import os

from celery import Celery
from kombu import Queue

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

app = Celery("santoahorro")
app.config_from_object("django.conf:settings", namespace="CELERY")

app.conf.task_queues = (
    Queue("default"),
    Queue("scrapers"),
    Queue("analytics"),
)
app.conf.task_default_queue = "default"
app.conf.timezone = "America/Argentina/Buenos_Aires"
app.conf.enable_utc = True
app.conf.task_acks_late = True
app.conf.worker_prefetch_multiplier = 1
app.conf.beat_schedule = {}

app.autodiscover_tasks()
