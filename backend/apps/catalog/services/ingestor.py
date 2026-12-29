import logging
from collections.abc import Iterable
from dataclasses import dataclass

from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.core.cache import cache
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.text import slugify
from santoahorro_scrapers.base.models import ScrapedDiscount, ScrapedStore
from santoahorro_scrapers.base.parsing import normalize_bank_key, today_argentina

from apps.catalog.choices import (
    DEFAULT_FULL_BASKET_STORE_TYPES,
    STORE_TYPE_DEFAULT_CATEGORIES,
    DiscountSource,
    DiscountStatus,
    ScrapeRunStatus,
    ScrapeRunType,
)
from apps.catalog.models import BankIssuer, Chain, Discount, PaymentMethod, ScrapeRun, Store

logger = logging.getLogger(__name__)

STORE_DEDUP_METERS = 40
BULK_BATCH_SIZE = 500
_CORE_TERM_FIELDS = (
    "payment_method_id",
    "bank_issuer_id",
    "benefit_type",
    "percent_off",
    "installments_count",
    "cap_amount_ars",
    "cap_period",
    "channel",
    "valid_days_mask",
    "applicable_categories",
    "excluded_categories",
)
_UPDATE_FIELDS = (
    *_CORE_TERM_FIELDS,
    "unified_cap_group",
    "valid_from",
    "valid_until",
    "is_stackable",
    "card_scope",
    "eligibility_note",
    "conditions",
    "source",
    "source_key",
    "status",
    "missed_runs_count",
    "upvotes_count",
    "downvotes_count",
    "last_scraped_at",
    "updated_at",
)


@dataclass
class IngestResult:
    source_key: str
    status: str
    fetched_count: int = 0
    created_count: int = 0
    updated_count: int = 0
    expired_count: int = 0
    skipped_count: int = 0
    scrape_run_id: str | None = None


def _has_street_number(address: str) -> bool:
    return any(ch.isdigit() for ch in address)


def _unique_slug(base_text: str, used_slugs: set[str], max_len: int = 180) -> str:
    root = slugify(base_text)[: max_len - 10].strip("-") or "store"
    candidate = root
    counter = 2
    while candidate in used_slugs:
        suffix = f"-{counter}"
        candidate = f"{root[: max_len - len(suffix)]}{suffix}"
        counter += 1
    used_slugs.add(candidate)
    return candidate


def bump_catalog_cache_versions(zones: Iterable[str] = ()) -> None:
    """Increment Valkey cache-version counters without failing ingestion if cache is unavailable."""
    keys = ["catalog:zone_ver", *(f"catalog:zone_ver:{z}" for z in sorted(set(zones)) if z)]
    for key in keys:
        try:
            cache.incr(key)
        except ValueError:
            try:
                cache.set(key, 1, timeout=None)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed setting cache version key %s: %s", key, exc)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed incrementing cache version key %s: %s", key, exc)


def record_failed_scrape_run(
    source_key: str,
    *,
    run_type: str = ScrapeRunType.PROMOS,
    error_summary: str,
    started_at=None,
) -> ScrapeRun:
    now = timezone.now()
    return ScrapeRun.objects.create(
        source_key=source_key,
        run_type=run_type,
        started_at=started_at or now,
        finished_at=now,
        status=ScrapeRunStatus.FAILED,
        error_summary=error_summary[:4000],
    )


def ingest_stores(
    stores: list[ScrapedStore],
    *,
    source_key: str = "amba_stores",
    run_status: str = ScrapeRunStatus.SUCCESS,
    error_summary: str = "",
    dry_run: bool = False,
) -> IngestResult:
    """Idempotently ingest AMBA stores with 40m PostGIS ST_DWithin deduplication."""
    started_at = timezone.now()
    result = IngestResult(source_key=source_key, status=run_status, fetched_count=len(stores))

    valid_chains = set(Chain.objects.values_list("id", flat=True))
    used_slugs = set(Store.objects.values_list("slug", flat=True))
    touched_zones: set[str] = set()

    with transaction.atomic():
        for item in stores:
            if item.chain_id and item.chain_id not in valid_chains:
                result.skipped_count += 1
                continue

            point = Point(item.longitude, item.latitude, srid=4326)
            existing = Store.objects.filter(
                external_source=item.external_source,
                external_id=item.external_id,
            ).first()

            if existing is None:
                nearby_qs = Store.objects.filter(location__dwithin=(point, D(m=STORE_DEDUP_METERS)))
                if item.chain_id:
                    nearby_qs = nearby_qs.filter(chain_id=item.chain_id)
                else:
                    nearby_qs = nearby_qs.filter(chain__isnull=True, store_type=item.store_type)
                existing = nearby_qs.first()

            is_full_basket = (
                item.is_full_basket
                if item.is_full_basket is not None
                else (item.store_type in DEFAULT_FULL_BASKET_STORE_TYPES)
            )
            default_cats = list(STORE_TYPE_DEFAULT_CATEGORIES.get(item.store_type, []))

            if existing is not None:
                changed = False
                if _has_street_number(item.address) and not _has_street_number(existing.address):
                    existing.address = item.address
                    changed = True
                if not existing.store_format and item.store_format:
                    existing.store_format = item.store_format
                    changed = True
                if not existing.barrio and item.barrio:
                    existing.barrio = item.barrio
                    changed = True
                if not existing.google_maps_url and item.google_maps_url:
                    existing.google_maps_url = item.google_maps_url
                    changed = True
                if changed:
                    if not dry_run:
                        existing.save()
                    result.updated_count += 1
                    touched_zones.add(existing.zona_amba)
                else:
                    result.skipped_count += 1
            else:
                slug = _unique_slug(f"{item.name}-{item.barrio}-{item.external_id}", used_slugs)
                if not dry_run:
                    Store.objects.create(
                        name=item.name,
                        slug=slug,
                        chain_id=item.chain_id,
                        store_format=item.store_format,
                        store_type=item.store_type,
                        is_full_basket=is_full_basket,
                        default_categories=default_cats,
                        address=item.address,
                        barrio=item.barrio,
                        zona_amba=item.zona_amba,
                        location=point,
                        google_maps_url=item.google_maps_url,
                        external_source=item.external_source,
                        external_id=item.external_id,
                    )
                result.created_count += 1
                touched_zones.add(item.zona_amba)

        if dry_run:
            transaction.set_rollback(True)
        else:
            run = ScrapeRun.objects.create(
                source_key=source_key,
                run_type=ScrapeRunType.STORES,
                started_at=started_at,
                finished_at=timezone.now(),
                status=run_status,
                fetched_count=result.fetched_count,
                created_count=result.created_count,
                updated_count=result.updated_count,
                skipped_count=result.skipped_count,
                error_summary=error_summary[:4000],
            )
            result.scrape_run_id = str(run.id)

    if not dry_run and (result.created_count or result.updated_count):
        bump_catalog_cache_versions(touched_zones)
    return result


def _core_terms_from_model(d: Discount) -> tuple:
    return (
        d.payment_method_id,
        d.bank_issuer_id,
        d.benefit_type,
        d.percent_off,
        d.installments_count,
        d.cap_amount_ars,
        d.cap_period,
        d.channel,
        d.valid_days_mask,
        tuple(d.applicable_categories) if d.applicable_categories is not None else None,
        tuple(d.excluded_categories or ()),
    )


def _core_terms_from_deal(deal: ScrapedDiscount, bank_id: str | None) -> tuple:
    return (
        deal.payment_method_id,
        bank_id,
        deal.benefit_type,
        deal.percent_off,
        deal.installments_count,
        deal.cap_amount_ars,
        deal.cap_period,
        deal.channel,
        deal.valid_days_mask,
        tuple(deal.applicable_categories) if deal.applicable_categories is not None else None,
        tuple(deal.excluded_categories or ()),
    )


def _resolve_bank_and_backfill(
    deal: ScrapedDiscount,
    by_id: dict[str, BankIssuer],
    by_bcra: dict[str, BankIssuer],
    by_hub: dict[str, BankIssuer],
    dry_run: bool,
) -> str | None:
    bank: BankIssuer | None = None
    if deal.bank_bcra_code:
        bcra = deal.bank_bcra_code.strip().zfill(4)
        bank = by_bcra.get(bcra)
    if bank is None and deal.bank_modo_hub_id:
        bank = by_hub.get(deal.bank_modo_hub_id.strip().lower())
    if bank is None and deal.bank_issuer_id:
        bank = by_id.get(deal.bank_issuer_id)
    if bank is None:
        normalized = normalize_bank_key(
            deal.bank_name,
            bcra_code=deal.bank_bcra_code,
            modo_hub_id=deal.bank_modo_hub_id,
        )
        if normalized:
            bank = by_id.get(normalized)

    if bank is None:
        return None

    hub = (deal.bank_modo_hub_id or "").strip().lower()
    if hub and not bank.modo_hub_id and hub not in by_hub:
        bank.modo_hub_id = hub
        by_hub[hub] = bank
        if not dry_run:
            bank.save(update_fields=["modo_hub_id"])
    return bank.id


def _match_stores_for_deal(
    deal: ScrapedDiscount,
    all_stores: list[tuple[str, str | None, str, str, str, str, str]],
) -> list[tuple[str, str]]:
    """Return list of (store_id, zona_amba) matching a ScrapedDiscount target."""
    if deal.store_external_id:
        return [
            (sid, zona)
            for sid, _cid, _st, _fmt, zona, ext_src, ext_id in all_stores
            if ext_id == deal.store_external_id
            and (not deal.store_external_source or ext_src == deal.store_external_source)
        ]

    fmt_set = {f.lower() for f in deal.store_format_filter} if deal.store_format_filter else None
    type_set = set(deal.store_type_filter) if deal.store_type_filter else None
    zona_set = set(deal.zona_amba_filter) if deal.zona_amba_filter else None

    matched: list[tuple[str, str]] = []
    for sid, cid, stype, sfmt, zona, _ext_src, _ext_id in all_stores:
        if deal.chain_id and cid != deal.chain_id:
            continue
        if type_set and stype not in type_set:
            continue
        if fmt_set and sfmt.lower() not in fmt_set:
            continue
        if zona_set and zona not in zona_set:
            continue
        matched.append((sid, zona))
    return matched


def ingest_discounts(
    source_key: str,
    deals: list[ScrapedDiscount],
    *,
    run_status: str = ScrapeRunStatus.SUCCESS,
    error_summary: str = "",
    dry_run: bool = False,
) -> IngestResult:
    """Idempotently upsert Oficial discounts, preserve votes, and expire stale entries safely."""
    started_at = timezone.now()
    today = today_argentina()
    result = IngestResult(source_key=source_key, status=run_status, fetched_count=len(deals))

    valid_pms = set(PaymentMethod.objects.values_list("id", flat=True))
    banks = list(BankIssuer.objects.all())
    by_id = {b.id: b for b in banks}
    by_bcra = {b.bcra_code.zfill(4): b for b in banks if b.bcra_code}
    by_hub = {b.modo_hub_id.lower(): b for b in banks if b.modo_hub_id}

    all_stores = list(
        Store.objects.values_list(
            "id",
            "chain_id",
            "store_type",
            "store_format",
            "zona_amba",
            "external_source",
            "external_id",
        )
    )

    # Deduplicate expanded (store_id, external_ref) entries within the same batch.
    expanded: dict[tuple[str, str], tuple[ScrapedDiscount, str | None, str]] = {}
    for deal in deals:
        if deal.payment_method_id not in valid_pms:
            result.skipped_count += 1
            continue
        bank_id = _resolve_bank_and_backfill(deal, by_id, by_bcra, by_hub, dry_run=dry_run)
        targets = _match_stores_for_deal(deal, all_stores)
        if not targets:
            result.skipped_count += 1
            continue
        for store_id, zona in targets:
            expanded[(str(store_id), deal.external_ref)] = (deal, bank_id, zona)

    touched_zones: set[str] = set()
    now = timezone.now()

    with transaction.atomic():
        ext_refs = {ref for _, ref in expanded}
        existing_rows = (
            Discount.objects.filter(external_ref__in=ext_refs)
            if ext_refs
            else Discount.objects.none()
        )
        existing_map: dict[tuple[str, str], Discount] = {
            (str(row.store_id), row.external_ref): row for row in existing_rows if row.external_ref
        }

        to_create: list[Discount] = []
        to_update: list[Discount] = []
        unchanged_ids: list = []

        for key, (deal, bank_id, zona) in expanded.items():
            store_id, ext_ref = key
            existing = existing_map.get(key)
            if existing is None:
                to_create.append(
                    Discount(
                        store_id=store_id,
                        payment_method_id=deal.payment_method_id,
                        bank_issuer_id=bank_id,
                        benefit_type=deal.benefit_type,
                        percent_off=deal.percent_off,
                        installments_count=deal.installments_count,
                        cap_amount_ars=deal.cap_amount_ars,
                        cap_period=deal.cap_period,
                        unified_cap_group=deal.unified_cap_group,
                        channel=deal.channel,
                        valid_days_mask=deal.valid_days_mask,
                        valid_from=deal.valid_from,
                        valid_until=deal.valid_until,
                        applicable_categories=deal.applicable_categories,
                        excluded_categories=deal.excluded_categories,
                        is_stackable=deal.is_stackable,
                        card_scope=deal.card_scope,
                        eligibility_note=deal.eligibility_note,
                        conditions=deal.conditions,
                        source=DiscountSource.OFICIAL,
                        source_key=source_key,
                        status=DiscountStatus.ACTIVE,
                        external_ref=ext_ref,
                        missed_runs_count=0,
                        last_scraped_at=now,
                    )
                )
                touched_zones.add(zona)
            else:
                terms_changed = _core_terms_from_model(existing) != _core_terms_from_deal(
                    deal, bank_id
                )
                meta_changed = (
                    existing.unified_cap_group != deal.unified_cap_group
                    or existing.valid_from != deal.valid_from
                    or existing.valid_until != deal.valid_until
                    or existing.is_stackable != deal.is_stackable
                    or existing.card_scope != deal.card_scope
                    or existing.eligibility_note != deal.eligibility_note
                    or existing.conditions != deal.conditions
                    or existing.source_key != source_key
                    or existing.missed_runs_count != 0
                )
                new_status = existing.status
                is_republishable = not deal.valid_until or deal.valid_until >= today
                if existing.status == DiscountStatus.EXPIRED and is_republishable:
                    new_status = DiscountStatus.ACTIVE

                if not (terms_changed or meta_changed or new_status != existing.status):
                    unchanged_ids.append(existing.id)
                    continue

                existing.source = DiscountSource.OFICIAL
                existing.source_key = source_key
                existing.missed_runs_count = 0
                existing.last_scraped_at = now
                existing.updated_at = now

                if terms_changed:
                    existing.payment_method_id = deal.payment_method_id
                    existing.bank_issuer_id = bank_id
                    existing.benefit_type = deal.benefit_type
                    existing.percent_off = deal.percent_off
                    existing.installments_count = deal.installments_count
                    existing.cap_amount_ars = deal.cap_amount_ars
                    existing.cap_period = deal.cap_period
                    existing.channel = deal.channel
                    existing.valid_days_mask = deal.valid_days_mask
                    existing.applicable_categories = deal.applicable_categories
                    existing.excluded_categories = deal.excluded_categories
                    existing.upvotes_count = 0
                    existing.downvotes_count = 0

                existing.unified_cap_group = deal.unified_cap_group
                existing.valid_from = deal.valid_from
                existing.valid_until = deal.valid_until
                existing.is_stackable = deal.is_stackable
                existing.card_scope = deal.card_scope
                existing.eligibility_note = deal.eligibility_note
                existing.conditions = deal.conditions
                existing.status = new_status

                to_update.append(existing)
                result.updated_count += 1
                touched_zones.add(zona)

        if to_create:
            Discount.objects.bulk_create(to_create, batch_size=BULK_BATCH_SIZE)
            result.created_count = len(to_create)
        if to_update:
            Discount.objects.bulk_update(
                to_update,
                fields=_UPDATE_FIELDS,
                batch_size=BULK_BATCH_SIZE,
            )
        if unchanged_ids:
            for i in range(0, len(unchanged_ids), 5000):
                chunk = unchanged_ids[i : i + 5000]
                Discount.objects.filter(id__in=chunk).update(
                    last_scraped_at=now,
                    missed_runs_count=0,
                )

        # Expire stale deals ONLY on full successful runs.
        if run_status == ScrapeRunStatus.SUCCESS and not dry_run:
            missing_qs = Discount.objects.filter(
                source=DiscountSource.OFICIAL,
                source_key=source_key,
                status=DiscountStatus.ACTIVE,
            ).filter(Q(last_scraped_at__lt=now) | Q(last_scraped_at__isnull=True))
            missing_qs.update(missed_runs_count=F("missed_runs_count") + 1)

            expire_qs = Discount.objects.filter(
                source=DiscountSource.OFICIAL,
                source_key=source_key,
                status=DiscountStatus.ACTIVE,
            ).filter(Q(missed_runs_count__gte=2) | Q(valid_until__lt=today))
            expired_zones = set(expire_qs.values_list("store__zona_amba", flat=True))
            result.expired_count = expire_qs.update(status=DiscountStatus.EXPIRED, updated_at=now)
            touched_zones.update(expired_zones)

        if dry_run:
            transaction.set_rollback(True)
        else:
            run = ScrapeRun.objects.create(
                source_key=source_key,
                run_type=ScrapeRunType.PROMOS,
                started_at=started_at,
                finished_at=timezone.now(),
                status=run_status,
                fetched_count=result.fetched_count,
                created_count=result.created_count,
                updated_count=result.updated_count,
                expired_count=result.expired_count,
                skipped_count=result.skipped_count,
                error_summary=error_summary[:4000],
            )
            result.scrape_run_id = str(run.id)

    if not dry_run and (result.created_count or result.updated_count or result.expired_count):
        bump_catalog_cache_versions(touched_zones)
    return result
