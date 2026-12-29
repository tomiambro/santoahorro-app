from datetime import timedelta
from io import StringIO

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from santoahorro_scrapers.base.models import ScrapedDiscount, ScrapedStore, weekdays_to_mask
from santoahorro_scrapers.base.parsing import today_argentina

from apps.accounts.models import User, UserRole
from apps.catalog.choices import DiscountSource, DiscountStatus, ScrapeRunStatus
from apps.catalog.models import BankIssuer, Discount, ScrapeRun, Store
from apps.catalog.services.ingestor import ingest_discounts, ingest_stores
from config.celery import app as celery_app


@pytest.mark.django_db
def test_ingest_stores_deduplicates_within_40m_and_merges_address() -> None:
    osm_store = ScrapedStore(
        external_source="osm_overpass",
        external_id="node/100",
        name="Coto San Martín",
        chain_id="coto",
        store_type="supermercado",
        is_full_basket=True,
        address="Coto San Martín, San Martín",
        barrio="San Martín",
        zona_amba="gba_norte",
        latitude=-34.5754,
        longitude=-58.5382,
    )
    res1 = ingest_stores([osm_store])
    assert res1.created_count == 1
    assert Store.objects.count() == 1

    # ~18m away with richer street number address -> merges instead of duplicating
    vtex_store = ScrapedStore(
        external_source="vtex_coto",
        external_id="COTO-SM",
        name="Coto San Martín",
        chain_id="coto",
        store_format="Hiper",
        store_type="supermercado",
        is_full_basket=True,
        address="Av. Balbín 2200",
        barrio="San Martín",
        zona_amba="gba_norte",
        latitude=-34.5755,
        longitude=-58.53835,
    )
    res2 = ingest_stores([vtex_store])
    assert res2.created_count == 0
    assert res2.updated_count == 1
    assert Store.objects.count() == 1
    merged = Store.objects.first()
    assert merged is not None
    assert merged.address == "Av. Balbín 2200"
    assert merged.store_format == "Hiper"
    assert ScrapeRun.objects.filter(source_key="amba_stores").count() == 2


@pytest.mark.django_db
def test_ingest_discounts_idempotent_vote_preservation_and_modo_backfill() -> None:
    ingest_stores(
        [
            ScrapedStore(
                external_source="osm_overpass",
                external_id="node/200",
                name="Jumbo Palermo",
                chain_id="jumbo",
                store_type="supermercado",
                address="Av. Bullrich 345",
                barrio="Palermo",
                zona_amba="caba",
                latitude=-34.5754,
                longitude=-58.4267,
            ),
            ScrapedStore(
                external_source="osm_overpass",
                external_id="node/201",
                name="Jumbo Martínez",
                chain_id="jumbo",
                store_type="supermercado",
                address="Av. Santa Fe 1500",
                barrio="Martínez",
                zona_amba="gba_norte",
                latitude=-34.489,
                longitude=-58.498,
            ),
        ]
    )
    assert Store.objects.filter(chain_id="jumbo").count() == 2
    bna = BankIssuer.objects.get(id="bna")
    assert bna.modo_hub_id is None

    cache.set("catalog:zone_ver", 10, timeout=None)
    deal = ScrapedDiscount(
        external_ref="modo:jumbo-20:bna",
        source_url="https://www.modo.com.ar/promos/jumbo-20",
        chain_id="jumbo",
        payment_method_id="modo",
        bank_bcra_code="0011",
        bank_modo_hub_id="nacion",
        benefit_type="cashback",
        percent_off=20,
        cap_amount_ars=25000,
        cap_period="mensual",
        min_purchase_ars=50000,
        channel="both",
        valid_days_mask=weekdays_to_mask(["tue", "thu"]),
        excluded_categories=["carnes"],
        conditions="20% de reintegro",
    )

    # Chain-level: 1 Discount row even though Jumbo has 2 stores
    res1 = ingest_discounts("modo_promos", [deal])
    assert res1.created_count == 1
    assert Discount.objects.filter(external_ref="modo:jumbo-20:bna").count() == 1
    assert cache.get("catalog:zone_ver") == 11

    bna.refresh_from_db()
    assert bna.modo_hub_id == "nacion"

    row = Discount.objects.get(external_ref="modo:jumbo-20:bna")
    assert row.chain_id == "jumbo"
    assert row.min_purchase_ars == 50000
    row.upvotes_count = 7
    row.downvotes_count = 1
    row.save(update_fields=["upvotes_count", "downvotes_count"])

    # Identical re-run: 0 created, votes preserved
    res2 = ingest_discounts("modo_promos", [deal])
    assert res2.created_count == 0
    assert res2.updated_count == 0
    row.refresh_from_db()
    assert row.upvotes_count == 7
    assert row.downvotes_count == 1

    # Changed core terms (min_purchase_ars 50000 -> 80000): votes reset cleanly
    updated_min = deal.model_copy(update={"min_purchase_ars": 80000})
    res3 = ingest_discounts("modo_promos", [updated_min])
    assert res3.updated_count == 1
    row.refresh_from_db()
    assert row.min_purchase_ars == 80000
    assert row.upvotes_count == 0
    assert row.downvotes_count == 0

    # Changed core terms (20% -> 25%): votes reset cleanly
    row.upvotes_count = 3
    row.save(update_fields=["upvotes_count"])
    updated_deal = updated_min.model_copy(update={"percent_off": 25})
    res4 = ingest_discounts("modo_promos", [updated_deal])
    assert res4.updated_count == 1
    row.refresh_from_db()
    assert row.percent_off == 25
    assert row.upvotes_count == 0
    assert row.downvotes_count == 0


@pytest.mark.django_db
def test_ingest_discounts_two_miss_expiry_and_failed_run_safety() -> None:
    ingest_stores(
        [
            ScrapedStore(
                external_source="vtex_dia",
                external_id="DIA-1",
                name="Día Belgrano",
                chain_id="dia",
                store_type="supermercado",
                address="Av. Cabildo 1500",
                barrio="Belgrano",
                zona_amba="caba",
                latitude=-34.567,
                longitude=-58.449,
            )
        ]
    )
    active_deal = ScrapedDiscount(
        external_ref="dia:keep-1",
        source_url="https://diaonline.supermercadosdia.com.ar/medios-de-pago-y-promociones",
        chain_id="dia",
        payment_method_id="credito",
        percent_off=15,
    )
    expired_date_deal = ScrapedDiscount(
        external_ref="dia:past-1",
        source_url="https://diaonline.supermercadosdia.com.ar/medios-de-pago-y-promociones",
        chain_id="dia",
        payment_method_id="debito",
        percent_off=10,
        valid_until=today_argentina() - timedelta(days=1),
    )
    ingest_discounts("dia_promos", [active_deal, expired_date_deal])

    # Past valid_until expires immediately on successful reconciliation
    assert Discount.objects.get(external_ref="dia:past-1").status == DiscountStatus.EXPIRED
    assert Discount.objects.get(external_ref="dia:keep-1").status == DiscountStatus.ACTIVE

    # Partial/failed run MUST NOT increment missed_runs_count or expire active deals
    ingest_discounts("dia_promos", [], run_status=ScrapeRunStatus.PARTIAL)
    keep = Discount.objects.get(external_ref="dia:keep-1")
    assert keep.missed_runs_count == 0
    assert keep.status == DiscountStatus.ACTIVE

    # First missed successful run: still ACTIVE, missed_runs_count == 1
    ingest_discounts("dia_promos", [], run_status=ScrapeRunStatus.SUCCESS)
    keep.refresh_from_db()
    assert keep.missed_runs_count == 1
    assert keep.status == DiscountStatus.ACTIVE

    # Second consecutive missed successful run: marked EXPIRED
    res_exp = ingest_discounts("dia_promos", [], run_status=ScrapeRunStatus.SUCCESS)
    keep.refresh_from_db()
    assert res_exp.expired_count == 1
    assert keep.status == DiscountStatus.EXPIRED
    assert keep.source == DiscountSource.OFICIAL


@pytest.mark.django_db
def test_commands_admin_and_celery_beat_schedule() -> None:
    out = StringIO()
    call_command("run_scraper", "--list", stdout=out)
    listing = out.getvalue()
    assert "modo_promos (http)" in listing
    assert "coto_promos (browser)" in listing

    # Celery beat schedule contains staggered tasks and dedicated browser queue
    queue_names = {q.name for q in celery_app.conf.task_queues}
    assert {"default", "scrapers", "scrapers_browser", "analytics"}.issubset(queue_names)
    assert "scrape-modo-daily" in celery_app.conf.beat_schedule
    assert celery_app.conf.beat_schedule["scrape-coto-browser-daily"]["options"]["queue"] == (
        "scrapers_browser"
    )

    admin_user = User.objects.create_superuser(
        username="scraperadmin",
        email="scraperadmin@santoahorro.ar",
        password="test-password-123!",
        role=UserRole.ADMIN,
    )
    ScrapeRun.objects.create(
        source_key="modo_promos",
        status=ScrapeRunStatus.SUCCESS,
        fetched_count=10,
        created_count=5,
    )
    client = Client()
    client.force_login(admin_user)
    resp = client.get(reverse("admin:catalog_scraperun_changelist"))
    assert resp.status_code == 200
    assert "modo_promos" in resp.content.decode()


@pytest.mark.django_db
def test_ingest_mercado_pago_wallet_keeps_bank_issuer_none() -> None:
    deal = ScrapedDiscount(
        external_ref="dia:mp-wallet-1",
        source_url="https://diaonline.supermercadosdia.com.ar/medios-de-pago-y-promociones",
        chain_id="dia",
        payment_method_id="mercado_pago",
        bank_issuer_id=None,
        bank_name="Mercado Pago",
        percent_off=10,
        conditions="Pagando con dinero en cuenta Mercado Pago",
    )
    res = ingest_discounts("dia_promos", [deal])
    assert res.created_count == 1
    row = Discount.objects.get(external_ref="dia:mp-wallet-1")
    assert row.payment_method_id == "mercado_pago"
    assert row.bank_issuer_id is None
