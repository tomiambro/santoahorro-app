import json
from datetime import UTC, date, datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest
from django.contrib.gis.geos import Point, Polygon
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import Client, override_settings

from apps.accounts.models import User
from apps.catalog.choices import (
    BenefitType,
    CapPeriod,
    CategorySlug,
    DiscountSource,
    DiscountStatus,
    StoreType,
    WeekdayBit,
    ZonaAmba,
)
from apps.catalog.models import BankIssuer, Chain, Discount, PaymentMethod, Store
from apps.catalog.services.ingestor import bump_catalog_cache_versions
from apps.community.models import DiscountVote, VoteValue


def _collect_plan_nodes(node: dict) -> list[dict]:
    nodes = [node]
    for child in node.get("Plans", []):
        nodes.extend(_collect_plan_nodes(child))
    return nodes


@pytest.fixture(autouse=True)
def _clear_valkey_cache():
    cache.clear()
    yield
    cache.clear()


def _create_store(
    *,
    name: str,
    slug: str,
    chain: Chain | None = None,
    store_type: str = StoreType.SUPERMERCADO,
    store_format: str = "",
    barrio: str = "Palermo",
    zona_amba: str = ZonaAmba.CABA,
    lat: float = -34.5889,
    lng: float = -58.4106,
    is_full_basket: bool | None = None,
    google_maps_url: str = "",
) -> Store:
    kwargs: dict = {
        "name": name,
        "slug": slug,
        "chain": chain,
        "store_type": store_type,
        "store_format": store_format,
        "address": f"Av. Test {slug}",
        "barrio": barrio,
        "zona_amba": zona_amba,
        "location": Point(lng, lat, srid=4326),
        "google_maps_url": google_maps_url,
    }
    if is_full_basket is not None:
        kwargs["is_full_basket"] = is_full_basket
    return Store.objects.create(**kwargs)


@pytest.mark.django_db
def test_catalog_meta_returns_reference_data_and_amba_barrios() -> None:
    client = Client()
    resp = client.get("/api/catalog/meta")
    assert resp.status_code == 200
    assert "public, max-age=300" in resp["Cache-Control"]
    assert "Cookie" not in resp.get("Vary", "")

    data = resp.json()
    assert len(data["payment_methods"]) == 8
    pm_map = {pm["id"]: pm["display_name"] for pm in data["payment_methods"]}
    assert pm_map["mercado_pago"] == "MP (dinero en cuenta)"

    assert len(data["bank_issuers"]) == 17
    bank_ids = {b["id"] for b in data["bank_issuers"]}
    assert "mercado_pago" in bank_ids
    assert "galicia" in bank_ids

    assert [c["slug"] for c in data["categories"]] == list(CategorySlug.values)
    barrio_slugs = {b["slug"] for b in data["barrios"]}
    assert {"palermo", "san-martin", "moron", "avellaneda"}.issubset(barrio_slugs)


@pytest.mark.django_db
def test_deals_today_chain_dedup_categories_one_stop_and_ranking() -> None:
    carrefour = Chain.objects.get(id="carrefour")
    coto = Chain.objects.get(id="coto")
    dia = Chain.objects.get(id="dia")
    farmacity = Chain.objects.get(id="farmacity")

    # 2 Carrefour branches -> should dedup to closer one with branches_nearby_count=2
    cf_near = _create_store(
        name="Carrefour Express Medrano",
        slug="cf-near",
        chain=carrefour,
        store_format="Express",
        lat=-34.5895,
        lng=-58.4110,
    )
    _create_store(
        name="Carrefour Hiper Salguero",
        slug="cf-far",
        chain=carrefour,
        store_format="Hiper",
        lat=-34.5960,
        lng=-58.4150,
    )
    _create_store(
        name="Coto Palermo",
        slug="coto-palermo",
        chain=coto,
        lat=-34.5920,
        lng=-58.4125,
    )
    _create_store(
        name="Día Palermo",
        slug="dia-palermo",
        chain=dia,
        lat=-34.5930,
        lng=-58.4130,
    )
    _create_store(
        name="Farmacity Palermo",
        slug="farma-palermo",
        chain=farmacity,
        store_type=StoreType.FARMACIA,
        is_full_basket=False,
        lat=-34.5887,
        lng=-58.4104,
    )
    # Standalone independent carnicería (auto-wrapped as 1:1 Chain)
    carniceria = _create_store(
        name="Carnicería Don Julio",
        slug="carniceria-don-julio",
        store_type=StoreType.CARNICERIA,
        is_full_basket=False,
        lat=-34.5900,
        lng=-58.4115,
    )

    modo = PaymentMethod.objects.get(id="modo")
    efectivo = PaymentMethod.objects.get(id="efectivo")
    credito = PaymentMethod.objects.get(id="credito")
    galicia = BankIssuer.objects.get(id="galicia")
    mp_issuer = BankIssuer.objects.get(id="mercado_pago")

    # Carrefour: 30% excl. carnes (OFICIAL) + 15% all categories (VECINOS) -> extra=1
    Discount.objects.create(
        chain=carrefour,
        payment_method=modo,
        bank_issuer=galicia,
        benefit_type=BenefitType.CASHBACK,
        percent_off=30,
        cap_amount_ars=15000,
        cap_period=CapPeriod.SEMANAL,
        excluded_categories=[CategorySlug.CARNES],
        source=DiscountSource.OFICIAL,
    )
    Discount.objects.create(
        chain=carrefour,
        payment_method=efectivo,
        benefit_type=BenefitType.INSTANT_DISCOUNT,
        percent_off=15,
        source=DiscountSource.VECINOS,
    )

    # Coto: 30% with HIGHER cap ($30.000) than Carrefour ($15.000), slightly further away
    Discount.objects.create(
        chain=coto,
        payment_method=modo,
        bank_issuer=galicia,
        benefit_type=BenefitType.CASHBACK,
        percent_off=30,
        cap_amount_ars=30000,
        cap_period=CapPeriod.MENSUAL,
        source=DiscountSource.OFICIAL,
    )

    # Día: installments-only promo (ranks after % off promos)
    Discount.objects.create(
        chain=dia,
        payment_method=credito,
        bank_issuer=mp_issuer,
        benefit_type=BenefitType.INSTALLMENTS,
        installments_count=3,
        min_purchase_ars=120000,
        percent_off=None,
        source=DiscountSource.OFICIAL,
    )

    # Farmacity: 40% (highest % overall, NOT full basket, only farmacia category)
    Discount.objects.create(
        chain=farmacity,
        payment_method=modo,
        benefit_type=BenefitType.CASHBACK,
        percent_off=40,
        cap_amount_ars=12000,
        cap_period=CapPeriod.MENSUAL,
        source=DiscountSource.OFICIAL,
    )

    # Carnicería: 35% (NOT full basket, beats excluded Carrefour for carnes)
    Discount.objects.create(
        chain=carniceria.chain,
        payment_method=efectivo,
        benefit_type=BenefitType.INSTANT_DISCOUNT,
        percent_off=35,
        source=DiscountSource.VECINOS,
    )

    # Hidden/expired/rejected promos must never appear
    Discount.objects.create(
        chain=dia,
        payment_method=efectivo,
        percent_off=90,
        source=DiscountSource.VECINOS,
        status=DiscountStatus.HIDDEN_PENDING_REVIEW,
    )

    client = Client()
    resp = client.get("/api/deals/today?lat=-34.5889&lng=-58.4106&radius_m=2500&limit=3")
    assert resp.status_code == 200
    assert resp["Cache-Control"] == "public, max-age=60, stale-while-revalidate=120"
    assert "Cookie" not in resp.get("Vary", "")

    data = resp.json()
    assert data["total_count"] == 5
    assert data["limit"] == 3
    assert len(data["top_deals"]) == 3

    # Section 1: Farmacity (40%) -> Carnicería (35%) -> Carrefour (30%, closer than Coto)
    assert [d["chain_id"] for d in data["top_deals"]] == [
        "farmacity",
        "carniceria-don-julio",
        "carrefour",
    ]
    cf_row = data["top_deals"][2]
    assert cf_row["store_id"] == str(cf_near.id)
    assert cf_row["branches_nearby_count"] == 2
    assert cf_row["extra_discounts_count"] == 1
    assert cf_row["name"] == "Carrefour"

    # limit=10 includes Coto then installments-only Día last
    resp_all = client.get("/api/deals/today?lat=-34.5889&lng=-58.4106&radius_m=2500&limit=10")
    all_deals = resp_all.json()["top_deals"]
    assert [d["chain_id"] for d in all_deals] == [
        "farmacity",
        "carniceria-don-julio",
        "carrefour",
        "coto",
        "dia",
    ]
    assert all_deals[4]["benefit_type"] == "installments"
    assert all_deals[4]["installments_count"] == 3
    assert all_deals[4]["min_purchase_ars"] == 120000
    assert all_deals[4]["bank_issuer_id"] == "mercado_pago"

    # Section 2: all 8 categories returned; Carrefour excluded from carnes -> carnicería wins
    winners = {row["category"]: row["deal"] for row in data["category_winners"]}
    assert list(winners.keys()) == list(CategorySlug.values)
    assert winners[CategorySlug.CARNES]["chain_id"] == "carniceria-don-julio"
    assert winners[CategorySlug.FARMACIA]["chain_id"] == "farmacity"
    assert winners[CategorySlug.ALMACEN]["chain_id"] == "carrefour"

    # Section 3: full-basket only (Farmacity 40% & Carnicería 35% excluded)
    # Coto ties Carrefour at 30%, Coto wins because cap $30.000 > $15.000
    assert data["one_stop_best"]["chain_id"] == "coto"


@pytest.mark.django_db
def test_two_level_payment_filters_and_mercado_pago_distinction() -> None:
    coto = Chain.objects.get(id="coto")
    jumbo = Chain.objects.get(id="jumbo")
    dia = Chain.objects.get(id="dia")
    _create_store(name="Coto", slug="coto-1", chain=coto)
    _create_store(name="Jumbo", slug="jumbo-1", chain=jumbo, lat=-34.5895, lng=-58.4110)
    _create_store(name="Día", slug="dia-1", chain=dia, lat=-34.5900, lng=-58.4115)

    modo = PaymentMethod.objects.get(id="modo")
    credito = PaymentMethod.objects.get(id="credito")
    mp_wallet = PaymentMethod.objects.get(id="mercado_pago")
    galicia = BankIssuer.objects.get(id="galicia")
    santander = BankIssuer.objects.get(id="santander")
    mp_issuer = BankIssuer.objects.get(id="mercado_pago")

    Discount.objects.create(chain=coto, payment_method=modo, bank_issuer=galicia, percent_off=25)
    Discount.objects.create(chain=jumbo, payment_method=modo, bank_issuer=santander, percent_off=30)
    Discount.objects.create(chain=dia, payment_method=modo, bank_issuer=None, percent_off=15)
    Discount.objects.create(
        chain=coto, payment_method=credito, bank_issuer=mp_issuer, percent_off=20
    )
    Discount.objects.create(chain=dia, payment_method=mp_wallet, bank_issuer=None, percent_off=10)

    client = Client()

    # Generic methods=modo matches all MODO promos regardless of bank
    generic = client.get("/api/deals/today?barrio=palermo&methods=modo").json()
    assert {d["chain_id"] for d in generic["top_deals"]} == {"coto", "jumbo", "dia"}

    # Specific pairs=modo:galicia matches MODO+Galicia and bank-agnostic MODO, excludes Santander
    galicia_only = client.get("/api/deals/today?barrio=palermo&pairs=modo:galicia").json()
    assert {d["chain_id"] for d in galicia_only["top_deals"]} == {"coto", "dia"}

    # MP wallet (MP dinero en cuenta) vs MP credit card issuer
    wallet = client.get("/api/deals/today?barrio=palermo&methods=mercado_pago").json()
    assert [d["chain_id"] for d in wallet["top_deals"]] == ["dia"]
    assert wallet["top_deals"][0]["payment_method_name"] == "MP (dinero en cuenta)"

    mp_card = client.get("/api/deals/today?barrio=palermo&pairs=credito:mercado_pago").json()
    assert [d["chain_id"] for d in mp_card["top_deals"]] == ["coto"]
    assert mp_card["top_deals"][0]["bank_issuer_id"] == "mercado_pago"


@pytest.mark.django_db
def test_barrio_lookup_validation_and_midnight_rollover_art() -> None:
    dia = Chain.objects.get(id="dia")
    _create_store(
        name="Día San Martín",
        slug="dia-sm",
        chain=dia,
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        lat=-34.5754,
        lng=-58.5382,
    )
    efectivo = PaymentMethod.objects.get(id="efectivo")
    Discount.objects.create(
        chain=dia,
        payment_method=efectivo,
        percent_off=20,
        valid_days_mask=WeekdayBit.MON,
        valid_from=date(2026, 12, 28),
        valid_until=date(2026, 12, 28),
    )
    Discount.objects.create(
        chain=dia,
        payment_method=efectivo,
        percent_off=30,
        valid_days_mask=WeekdayBit.TUE,
        valid_from=date(2026, 12, 29),
        valid_until=date(2026, 12, 29),
    )

    client = Client()
    assert client.get("/api/deals/today").status_code == 422
    assert client.get("/api/deals/today?barrio=desconocido").status_code == 422
    assert client.get("/api/deals/today?lat=-34.6").status_code == 422
    assert client.get("/api/deals/today?barrio=palermo&pairs=modo:").status_code == 422

    # 2026-12-29T01:30:00Z = Monday 2026-12-28 22:30 ART
    with patch(
        "apps.catalog.services.queries.timezone.now",
        return_value=datetime(2026, 12, 29, 1, 30, 0, tzinfo=UTC),
    ):
        mon_resp = client.get("/api/deals/today?barrio=San%20Mart%C3%ADn")
        assert mon_resp.status_code == 200
        mon_data = mon_resp.json()
        assert mon_data["barrio"] == "san-martin"
        assert mon_data["effective_date"] == "2026-12-28"
        assert mon_data["top_deals"][0]["percent_off"] == 20

    # 2026-12-29T03:30:00Z = Tuesday 2026-12-29 00:30 ART
    with patch(
        "apps.catalog.services.queries.timezone.now",
        return_value=datetime(2026, 12, 29, 3, 30, 0, tzinfo=UTC),
    ):
        tue_resp = client.get("/api/deals/today?barrio=san-martin")
        assert tue_resp.status_code == 200
        tue_data = tue_resp.json()
        assert tue_data["effective_date"] == "2026-12-29"
        assert tue_data["top_deals"][0]["percent_off"] == 30


@pytest.mark.django_db
def test_map_deals_bbox_radius_categories_truncation_and_gist_plan() -> None:
    carrefour = Chain.objects.get(id="carrefour")
    farmacity = Chain.objects.get(id="farmacity")
    for i in range(4):
        _create_store(
            name=f"Carrefour {i}",
            slug=f"cf-map-{i}",
            chain=carrefour,
            lat=-34.588 - i * 0.002,
            lng=-58.410 - i * 0.002,
        )
    _create_store(
        name="Farmacity Map",
        slug="farma-map",
        chain=farmacity,
        store_type=StoreType.FARMACIA,
        is_full_basket=False,
        lat=-34.589,
        lng=-58.411,
    )
    # Far outside bbox (Córdoba)
    _create_store(
        name="Carrefour Córdoba",
        slug="cf-cba",
        chain=carrefour,
        barrio="Córdoba",
        zona_amba=ZonaAmba.CABA,
        lat=-31.42,
        lng=-64.18,
    )

    modo = PaymentMethod.objects.get(id="modo")
    efectivo = PaymentMethod.objects.get(id="efectivo")
    Discount.objects.create(chain=carrefour, payment_method=modo, percent_off=25)
    Discount.objects.create(
        chain=carrefour,
        payment_method=efectivo,
        percent_off=10,
        excluded_categories=[CategorySlug.CARNES],
    )
    Discount.objects.create(chain=farmacity, payment_method=modo, percent_off=30)

    client = Client()
    assert client.get("/api/deals/map").status_code == 422
    assert client.get("/api/deals/map?bbox=-60,-36,-55,-32").status_code == 422  # > 2 deg

    bbox_resp = client.get("/api/deals/map?bbox=-58.45,-34.62,-58.38,-34.56&limit=3")
    assert bbox_resp.status_code == 200
    bbox_data = bbox_resp.json()
    assert bbox_data["total_count"] == 5
    assert bbox_data["truncated"] is True
    assert len(bbox_data["pins"]) == 3
    cf_pin = next(p for p in bbox_data["pins"] if p["chain_id"] == "carrefour")
    assert cf_pin["percent_off"] == 25
    assert cf_pin["extra_discounts_count"] == 1

    cat_resp = client.get("/api/deals/map?bbox=-58.45,-34.62,-58.38,-34.56&categories=farmacia")
    cat_data = cat_resp.json()
    assert cat_data["total_count"] == 1
    assert cat_data["pins"][0]["chain_id"] == "farmacity"

    radius_resp = client.get("/api/deals/map?lat=-34.589&lng=-58.411&radius_m=1000")
    assert radius_resp.status_code == 200
    assert radius_resp.json()["total_count"] >= 2

    # Confirm bbox ST_Intersects on geography uses GIST index with realistic table size
    bulk_stores = [
        Store(
            name=f"Gist Map {i}",
            slug=f"gist-map-{i}",
            chain_id="carrefour",
            store_type=StoreType.SUPERMERCADO,
            address=f"Calle {i}",
            barrio="Palermo",
            zona_amba=ZonaAmba.CABA,
            location=Point(-58.75 + (i % 30) * 0.015, -34.80 + (i // 30) * 0.02, srid=4326),
        )
        for i in range(400)
    ]
    Store.objects.bulk_create(bulk_stores)
    poly = Polygon.from_bbox((-58.45, -34.62, -58.38, -34.56))
    poly.srid = 4326
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE catalog_store")
        cursor.execute(
            "EXPLAIN (FORMAT JSON) SELECT id FROM catalog_store "
            "WHERE ST_Intersects(location, ST_GeogFromWKB(%s))",
            [bytes(poly.wkb)],
        )
        plan = cursor.fetchone()[0]
        if isinstance(plan, str):
            plan = json.loads(plan)
        nodes = _collect_plan_nodes(plan[0]["Plan"])
        assert "catalog_store_location" in json.dumps(plan), f"No GIST index in {plan}"
        assert any("Index" in n.get("Node Type", "") for n in nodes)


@pytest.mark.django_db
def test_store_detail_viewer_vote_isolation_and_nearby_branches() -> None:
    coto = Chain.objects.get(id="coto")
    branch_a = _create_store(name="Coto A", slug="coto-a", chain=coto, lat=-34.5889, lng=-58.4106)
    branch_b = _create_store(name="Coto B", slug="coto-b", chain=coto, lat=-34.5950, lng=-58.4150)
    solo = _create_store(
        name="Panadería Sol",
        slug="panaderia-sol",
        store_type=StoreType.PANADERIA,
        is_full_basket=False,
        lat=-34.5890,
        lng=-58.4107,
    )

    modo = PaymentMethod.objects.get(id="modo")
    deal = Discount.objects.create(
        chain=coto,
        payment_method=modo,
        percent_off=25,
        min_purchase_ars=40000,
        valid_days_mask=WeekdayBit.ALL_DAYS,
        source=DiscountSource.OFICIAL,
    )
    user = User.objects.create_user(username="voter", email="voter@example.com", password="pw")
    DiscountVote.objects.create(discount=deal, user=user, vote=VoteValue.UP)

    anon_client = Client()
    auth_client = Client()
    auth_client.force_login(user)

    # 404 on unknown UUID
    assert anon_client.get("/api/stores/00000000-0000-0000-0000-000000000000").status_code == 404

    # Authenticated request gets viewer_vote=1 and private Cache-Control
    auth_resp = auth_client.get(f"/api/stores/{branch_a.id}?lat=-34.5889&lng=-58.4106")
    assert auth_resp.status_code == 200
    assert auth_resp["Cache-Control"] == "private, max-age=30"
    assert "Cookie" in auth_resp.get("Vary", "")
    auth_data = auth_resp.json()
    assert auth_data["discounts"][0]["viewer_vote"] == 1
    assert auth_data["discounts"][0]["min_purchase_ars"] == 40000
    assert auth_data["discounts"][0]["valid_days_label"] == "Todos los días"
    assert auth_data["discounts"][0]["is_valid_today"] is True
    assert [b["store_id"] for b in auth_data["nearby_branches"]] == [str(branch_b.id)]

    # Subsequent anonymous request hits cache WITHOUT leaking viewer_vote
    anon_resp = anon_client.get(f"/api/stores/{branch_a.id}?lat=-34.5889&lng=-58.4106")
    assert anon_resp.status_code == 200
    assert anon_resp["Cache-Control"] == "public, max-age=60, stale-while-revalidate=120"
    assert "Cookie" not in anon_resp.get("Vary", "")
    assert anon_resp.json()["discounts"][0]["viewer_vote"] is None

    # Single-store chain has empty nearby_branches
    solo_data = anon_client.get(f"/api/stores/{solo.id}").json()
    assert solo_data["is_single_store"] is True
    assert solo_data["nearby_branches"] == []


@pytest.mark.django_db
def test_valkey_cache_hit_invalidation_and_rate_limit(django_assert_num_queries) -> None:
    dia = Chain.objects.get(id="dia")
    _create_store(name="Día Cache", slug="dia-cache", chain=dia)
    efectivo = PaymentMethod.objects.get(id="efectivo")
    discount = Discount.objects.create(chain=dia, payment_method=efectivo, percent_off=15)

    client = Client()
    url = "/api/deals/today?barrio=palermo"
    first = client.get(url)
    assert first.status_code == 200
    assert first.json()["top_deals"][0]["percent_off"] == 15

    # Warm Valkey hit runs 0 DB queries
    with django_assert_num_queries(0):
        second = client.get(url)
    assert second.status_code == 200
    assert second.json()["top_deals"][0]["percent_off"] == 15

    # Bumping catalog cache version invalidates immediately
    discount.percent_off = 35
    discount.save(update_fields=["percent_off"])
    bump_catalog_cache_versions([ZonaAmba.CABA])
    third = client.get(url)
    assert third.status_code == 200
    assert third.json()["top_deals"][0]["percent_off"] == 35

    with override_settings(CATALOG_READ_RATE_LIMIT=2):
        cache.clear()
        assert client.get(url).status_code == 200
        assert client.get(url).status_code == 200
        blocked = client.get(url)
        assert blocked.status_code == 429
        assert int(blocked["Retry-After"]) >= 1


def test_export_openapi_command_and_drift_check(tmp_path: Path) -> None:
    out = StringIO()
    call_command("export_openapi", stdout=out)
    parsed = json.loads(out.getvalue())
    for path in (
        "/api/catalog/meta",
        "/api/deals/today",
        "/api/deals/map",
        "/api/stores/{store_id}",
    ):
        assert path in parsed["paths"]

    schema_file = tmp_path / "openapi.json"
    call_command("export_openapi", "--output", str(schema_file))
    call_command("export_openapi", "--check", str(schema_file))

    schema_file.write_text('{"drifted": true}\n', encoding="utf-8")
    with pytest.raises(CommandError, match="drift"):
        call_command("export_openapi", "--check", str(schema_file))
