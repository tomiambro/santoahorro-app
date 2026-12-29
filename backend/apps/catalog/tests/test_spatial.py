import json

import pytest
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import connection

from apps.catalog.choices import BenefitType, DiscountSource, DiscountStatus, StoreType, ZonaAmba
from apps.catalog.models import BankIssuer, Chain, Discount, PaymentMethod, Store


def _collect_plan_nodes(node: dict) -> list[dict]:
    nodes = [node]
    for child in node.get("Plans", []):
        nodes.extend(_collect_plan_nodes(child))
    return nodes


@pytest.mark.django_db
def test_postgis_distance_and_dwithin_amba() -> None:
    san_martin_center = Point(-58.5382, -34.5754, srid=4326)
    near_store = Store.objects.create(
        name="Carnicería San Martín",
        slug="carniceria-san-martin",
        store_type=StoreType.CARNICERIA,
        address="Belgrano 3500",
        barrio="San Martín",
        zona_amba=ZonaAmba.GBA_NORTE,
        location=Point(-58.5360, -34.5740, srid=4326),
    )
    palermo_store = Store.objects.create(
        name="Super Palermo",
        slug="super-palermo",
        store_type=StoreType.SUPERMERCADO,
        address="Av. Santa Fe 3200",
        barrio="Palermo",
        zona_amba=ZonaAmba.CABA,
        location=Point(-58.4106, -34.5889, srid=4326),
    )

    nearby = list(
        Store.objects.filter(location__dwithin=(san_martin_center, D(m=500)))
        .annotate(distance=Distance("location", san_martin_center))
        .order_by("distance")
    )
    assert [s.id for s in nearby] == [near_store.id]
    assert 200 < nearby[0].distance.m < 300

    all_sorted = list(
        Store.objects.annotate(distance=Distance("location", san_martin_center)).order_by(
            "distance"
        )
    )
    assert [s.id for s in all_sorted] == [near_store.id, palermo_store.id]
    assert all_sorted[1].distance.km > 10


@pytest.mark.django_db
def test_explain_uses_gist_and_active_ranking_indexes() -> None:
    pm = PaymentMethod.objects.get(id="modo")
    banks = list(BankIssuer.objects.all()[:4])

    chains = [
        Chain(
            id=f"amba-chain-{i}",
            display_name=f"AMBA Chain {i}",
            store_type=StoreType.SUPERMERCADO,
            is_full_basket_chain=True,
            is_single_store=True,
        )
        for i in range(300)
    ]
    Chain.objects.bulk_create(chains)

    stores = []
    for i in range(300):
        lon = -58.65 + (i % 30) * 0.012
        lat = -34.72 + (i // 30) * 0.025
        stores.append(
            Store(
                name=f"AMBA Store {i}",
                slug=f"amba-store-{i}",
                chain_id=f"amba-chain-{i}",
                store_type=StoreType.SUPERMERCADO,
                is_full_basket=True,
                address=f"Calle {i}",
                barrio="San Martín" if i % 2 == 0 else "Palermo",
                zona_amba=ZonaAmba.GBA_NORTE if i % 2 == 0 else ZonaAmba.CABA,
                location=Point(lon, lat, srid=4326),
            )
        )
    Store.objects.bulk_create(stores)

    discounts = []
    for i in range(1000):
        discounts.append(
            Discount(
                chain_id=f"amba-chain-{i % len(chains)}",
                payment_method=pm,
                bank_issuer=banks[i % len(banks)],
                benefit_type=BenefitType.CASHBACK,
                percent_off=10 + (i % 30),
                source=DiscountSource.OFICIAL,
                status=DiscountStatus.ACTIVE if i % 5 != 0 else DiscountStatus.EXPIRED,
            )
        )
    Discount.objects.bulk_create(discounts)

    target_chain_id = chains[0].id
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE catalog_store")
        cursor.execute("ANALYZE catalog_discount")

        cursor.execute(
            """
            EXPLAIN (FORMAT JSON)
            SELECT id, name
            FROM catalog_store
            WHERE ST_DWithin(
                location,
                ST_GeogFromText('SRID=4326;POINT(-58.5382 -34.5754)'),
                800
            )
            """
        )
        spatial_plan = cursor.fetchone()[0]
        if isinstance(spatial_plan, str):
            spatial_plan = json.loads(spatial_plan)
        spatial_text = json.dumps(spatial_plan)
        assert "catalog_store_location" in spatial_text
        spatial_nodes = _collect_plan_nodes(spatial_plan[0]["Plan"])
        assert any("Index" in n.get("Node Type", "") for n in spatial_nodes)

        cursor.execute(
            """
            EXPLAIN (FORMAT JSON)
            SELECT id, percent_off
            FROM catalog_discount
            WHERE status = 'active'
              AND chain_id = %s
              AND payment_method_id = 'modo'
            ORDER BY percent_off DESC
            LIMIT 10
            """,
            [target_chain_id],
        )
        ranking_plan = cursor.fetchone()[0]
        if isinstance(ranking_plan, str):
            ranking_plan = json.loads(ranking_plan)
        ranking_nodes = _collect_plan_nodes(ranking_plan[0]["Plan"])
        assert any(n.get("Index Name") == "idx_discount_active_ranking" for n in ranking_nodes), (
            f"Expected idx_discount_active_ranking, got: {json.dumps(ranking_plan)}"
        )
