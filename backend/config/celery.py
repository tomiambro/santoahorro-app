import os

from celery import Celery
from celery.schedules import crontab
from kombu import Queue

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

app = Celery("santoahorro")
app.config_from_object("django.conf:settings", namespace="CELERY")

app.conf.task_queues = (
    Queue("default"),
    Queue("scrapers"),
    Queue("scrapers_browser"),
    Queue("analytics"),
)
app.conf.task_default_queue = "default"
app.conf.task_routes = {
    "apps.analytics.tasks.*": {"queue": "analytics"},
}
app.conf.timezone = "America/Argentina/Buenos_Aires"
app.conf.enable_utc = True
app.conf.task_acks_late = True
app.conf.worker_prefetch_multiplier = 1
app.conf.beat_schedule = {
    "seed-amba-stores-weekly": {
        "task": "apps.catalog.tasks.seed_amba_stores_task",
        "schedule": crontab(hour=4, minute=0, day_of_week="sun"),
        "options": {"queue": "scrapers"},
    },
    "scrape-modo-daily": {
        "task": "apps.catalog.tasks.run_promo_scraper_task",
        "schedule": crontab(hour=5, minute=0),
        "args": ("modo_promos",),
        "options": {"queue": "scrapers"},
    },
    "scrape-cuenta-dni-daily": {
        "task": "apps.catalog.tasks.run_promo_scraper_task",
        "schedule": crontab(hour=5, minute=15),
        "args": ("cuenta_dni",),
        "options": {"queue": "scrapers"},
    },
    "scrape-jumbo-daily": {
        "task": "apps.catalog.tasks.run_promo_scraper_task",
        "schedule": crontab(hour=5, minute=30),
        "args": ("jumbo_promos",),
        "options": {"queue": "scrapers"},
    },
    "scrape-dia-daily": {
        "task": "apps.catalog.tasks.run_promo_scraper_task",
        "schedule": crontab(hour=5, minute=45),
        "args": ("dia_promos",),
        "options": {"queue": "scrapers"},
    },
    "scrape-farmacity-daily": {
        "task": "apps.catalog.tasks.run_promo_scraper_task",
        "schedule": crontab(hour=6, minute=0),
        "args": ("farmacity_promos",),
        "options": {"queue": "scrapers"},
    },
    "scrape-coto-browser-daily": {
        "task": "apps.catalog.tasks.run_browser_promo_scraper_task",
        "schedule": crontab(hour=6, minute=15),
        "args": ("coto_promos",),
        "options": {"queue": "scrapers_browser"},
    },
}

app.autodiscover_tasks()
