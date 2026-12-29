import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="apps.analytics.tasks.record_auth_event", queue="analytics")
def record_auth_event(event_type: str, user_id: str) -> dict[str, str]:
    """Buffer non-PII authentication lifecycle events for the Phase 1 telemetry pipeline.

    PER-164 will persist these events into monthly-partitioned Postgres telemetry tables.
    """
    logger.info("analytics_event type=%s user_id=%s", event_type, user_id)
    return {"event_type": event_type, "user_id": user_id}
