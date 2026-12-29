from django.core.management.base import BaseCommand
from django.utils import timezone
from santoahorro_scrapers.seeders import seed_all_amba_stores

from apps.catalog.choices import ScrapeRunStatus, ScrapeRunType
from apps.catalog.services.ingestor import ingest_stores, record_failed_scrape_run


class Command(BaseCommand):
    help = "Seed AMBA physical store locations via VTEX pickup APIs and OSM Overpass."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--sources",
            default="vtex,osm",
            help="Comma-separated sources to run (default: vtex,osm).",
        )
        parser.add_argument(
            "--chains",
            default="",
            help="Optional comma-separated chain slugs (e.g. carrefour,coto,dia).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Run fetch/parse/matching without committing changes to Postgres.",
        )

    def handle(self, *args, **options) -> None:
        started_at = timezone.now()
        sources = [s.strip() for s in options["sources"].split(",") if s.strip()]
        chains = [c.strip() for c in options["chains"].split(",") if c.strip()] or None
        dry_run: bool = options["dry_run"]

        batch = seed_all_amba_stores(sources=sources, chains=chains)
        error_summary = "; ".join(f"{k}: {v}" for k, v in batch.errors.items())

        if not batch.stores and batch.errors:
            if not dry_run:
                record_failed_scrape_run(
                    "amba_stores",
                    run_type=ScrapeRunType.STORES,
                    error_summary=error_summary,
                    started_at=started_at,
                )
            self.stderr.write(self.style.ERROR(f"Store seeding failed: {error_summary}"))
            return

        status = ScrapeRunStatus.PARTIAL if batch.errors else ScrapeRunStatus.SUCCESS
        result = ingest_stores(
            batch.stores,
            source_key="amba_stores",
            run_status=status,
            error_summary=error_summary,
            dry_run=dry_run,
        )
        mode = " [DRY RUN]" if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"amba_stores{mode} [{result.status}]: fetched={result.fetched_count} "
                f"created={result.created_count} updated={result.updated_count} "
                f"skipped={result.skipped_count}"
            )
        )
        if error_summary:
            self.stdout.write(self.style.WARNING(f"Partial errors: {error_summary}"))
