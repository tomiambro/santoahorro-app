from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from santoahorro_scrapers.base import BrowserUnavailableError, SourceBlockedError
from santoahorro_scrapers.registry import get_scraper, list_scraper_keys

from apps.catalog.choices import ScrapeRunStatus, ScrapeRunType
from apps.catalog.services.ingestor import ingest_discounts, record_failed_scrape_run


class Command(BaseCommand):
    help = "Run one or all registered Oficial promo scrapers and ingest results into PostGIS."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "source_key",
            nargs="?",
            help="Scraper source_key (or 'all'). Omit with --list to inspect available keys.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Fetch and simulate upsert without persisting changes.",
        )
        parser.add_argument(
            "--list",
            action="store_true",
            help="List registered scraper source keys and exit.",
        )

    def handle(self, *args, **options) -> None:
        available = list_scraper_keys()
        if options["list"]:
            for key in available:
                scraper = get_scraper(key)
                tier = "browser" if scraper.uses_browser else "http"
                self.stdout.write(f"{key} ({tier})")
            return

        target = options["source_key"]
        if not target:
            raise CommandError("Provide a source_key, 'all', or --list.")

        keys = available if target == "all" else [target]
        dry_run: bool = options["dry_run"]

        for key in keys:
            if key not in available:
                raise CommandError(f"Unknown scraper {key!r}. Available: {', '.join(available)}")
            self._run_one(key, dry_run=dry_run)

    def _run_one(self, source_key: str, *, dry_run: bool) -> None:
        started_at = timezone.now()
        scraper = get_scraper(source_key)
        try:
            deals = scraper.run()
        except (BrowserUnavailableError, SourceBlockedError) as exc:
            if not dry_run:
                record_failed_scrape_run(
                    source_key,
                    run_type=ScrapeRunType.PROMOS,
                    error_summary=str(exc),
                    started_at=started_at,
                )
            self.stdout.write(self.style.WARNING(f"{source_key} [skipped/blocked]: {exc}"))
            return
        except Exception as exc:  # noqa: BLE001 — isolate per-scraper errors
            if not dry_run:
                record_failed_scrape_run(
                    source_key,
                    run_type=ScrapeRunType.PROMOS,
                    error_summary=str(exc),
                    started_at=started_at,
                )
            self.stderr.write(self.style.ERROR(f"{source_key} [failed]: {exc}"))
            return

        result = ingest_discounts(
            source_key,
            deals,
            run_status=ScrapeRunStatus.SUCCESS,
            dry_run=dry_run,
        )
        mode = " [DRY RUN]" if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{source_key}{mode} [{result.status}]: fetched={result.fetched_count} "
                f"created={result.created_count} updated={result.updated_count} "
                f"expired={result.expired_count} skipped={result.skipped_count}"
            )
        )
