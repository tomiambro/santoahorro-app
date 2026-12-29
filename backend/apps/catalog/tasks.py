import logging

from celery import shared_task
from django.utils import timezone
from santoahorro_scrapers.base import BrowserUnavailableError, SourceBlockedError
from santoahorro_scrapers.registry import get_scraper
from santoahorro_scrapers.seeders import seed_all_amba_stores

from apps.catalog.choices import ScrapeRunStatus, ScrapeRunType
from apps.catalog.services.ingestor import (
    ingest_discounts,
    ingest_stores,
    record_failed_scrape_run,
)

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    queue="scrapers",
    autoretry_for=(RuntimeError, ConnectionError, TimeoutError),
    retry_backoff=True,
    max_retries=2,
)
def seed_amba_stores_task(self) -> dict[str, int | str]:
    started_at = timezone.now()
    batch = seed_all_amba_stores()
    error_summary = "; ".join(f"{k}: {v}" for k, v in batch.errors.items())
    if not batch.stores and batch.errors:
        record_failed_scrape_run(
            "amba_stores",
            run_type=ScrapeRunType.STORES,
            error_summary=error_summary,
            started_at=started_at,
        )
        return {"status": ScrapeRunStatus.FAILED, "error": error_summary}

    status = ScrapeRunStatus.PARTIAL if batch.errors else ScrapeRunStatus.SUCCESS
    res = ingest_stores(
        batch.stores,
        source_key="amba_stores",
        run_status=status,
        error_summary=error_summary,
    )
    return {
        "status": res.status,
        "fetched": res.fetched_count,
        "created": res.created_count,
        "updated": res.updated_count,
        "skipped": res.skipped_count,
    }


def _execute_scraper(source_key: str) -> dict[str, int | str]:
    started_at = timezone.now()
    scraper = get_scraper(source_key)
    try:
        deals = scraper.run()
    except (BrowserUnavailableError, SourceBlockedError) as exc:
        logger.warning("Scraper %s unavailable/blocked: %s", source_key, exc)
        record_failed_scrape_run(
            source_key,
            run_type=ScrapeRunType.PROMOS,
            error_summary=str(exc),
            started_at=started_at,
        )
        return {"status": ScrapeRunStatus.FAILED, "source_key": source_key, "error": str(exc)}
    except Exception as exc:
        logger.exception("Scraper %s failed", source_key)
        record_failed_scrape_run(
            source_key,
            run_type=ScrapeRunType.PROMOS,
            error_summary=str(exc),
            started_at=started_at,
        )
        raise

    res = ingest_discounts(source_key, deals, run_status=ScrapeRunStatus.SUCCESS)
    return {
        "status": res.status,
        "source_key": source_key,
        "fetched": res.fetched_count,
        "created": res.created_count,
        "updated": res.updated_count,
        "expired": res.expired_count,
        "skipped": res.skipped_count,
    }


@shared_task(
    bind=True,
    queue="scrapers",
    autoretry_for=(RuntimeError, ConnectionError, TimeoutError),
    retry_backoff=True,
    max_retries=2,
)
def run_promo_scraper_task(self, source_key: str) -> dict[str, int | str]:
    return _execute_scraper(source_key)


@shared_task(
    bind=True,
    queue="scrapers_browser",
    autoretry_for=(TimeoutError,),
    retry_backoff=True,
    max_retries=1,
)
def run_browser_promo_scraper_task(self, source_key: str) -> dict[str, int | str]:
    return _execute_scraper(source_key)
