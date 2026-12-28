import logging

from django.core.cache import cache
from django.db import connection
from ninja import Router, Schema, Status

logger = logging.getLogger(__name__)
router = Router(tags=["core"])


class HealthResponse(Schema):
    status: str
    db: str
    postgis: str | None
    cache: str


class MetaResponse(Schema):
    service: str
    version: str
    timezone: str


@router.get("/health", response={200: HealthResponse, 503: HealthResponse})
def healthcheck(request):
    db_ok = False
    postgis_version: str | None = None
    cache_ok = False

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT PostGIS_Version();")
            row = cursor.fetchone()
            if row and row[0]:
                postgis_version = str(row[0]).split(" ", maxsplit=1)[0]
                db_ok = True
    except Exception:
        logger.warning("Healthcheck database probe failed", exc_info=True)

    try:
        cache_backend = getattr(cache, "_cache", None)
        client = getattr(cache_backend, "get_client", None)
        if callable(client):
            cache_ok = bool(client().ping())
        else:
            probe_key = "health:ping"
            cache.set(probe_key, "ok", timeout=10)
            cache_ok = cache.get(probe_key) == "ok"
    except Exception:
        logger.warning("Healthcheck cache probe failed", exc_info=True)

    healthy = db_ok and cache_ok
    payload = HealthResponse(
        status="ok" if healthy else "degraded",
        db="ok" if db_ok else "error",
        postgis=postgis_version if db_ok else None,
        cache="ok" if cache_ok else "error",
    )
    return Status(200 if healthy else 503, payload)


@router.get("/meta", response=MetaResponse)
def service_meta(request):
    return MetaResponse(
        service="santoahorro-api",
        version="0.1.0",
        timezone="America/Argentina/Buenos_Aires",
    )
