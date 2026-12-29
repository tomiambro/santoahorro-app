"""Benchmark /api/deals/today and /api/deals/map across 5,000+ synthetic AMBA stores."""

import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

import django  # noqa: E402

django.setup()

from django.contrib.gis.geos import Point, Polygon  # noqa: E402
from django.core.cache import cache  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402

from apps.catalog.choices import BenefitType, DiscountSource, StoreType, ZonaAmba  # noqa: E402
from apps.catalog.models import BankIssuer, Chain, Discount, PaymentMethod, Store  # noqa: E402

PREFIX = "bench161-"


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


def _measure(client: Client, url: str, iterations: int, *, clear_cache: bool) -> list[float]:
    samples: list[float] = []
    for _ in range(iterations):
        if clear_cache:
            cache.clear()
        start = time.perf_counter()
        resp = client.get(url)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        if resp.status_code != 200:
            raise RuntimeError(f"Benchmark request failed ({resp.status_code}): {resp.content!r}")
        samples.append(elapsed_ms)
    return samples


def main() -> None:
    created_chain_ids: list[str] = []
    try:
        base_chains = list(Chain.objects.exclude(id__startswith=PREFIX).order_by("id")[:9])
        single_chains = [
            Chain(
                id=f"{PREFIX}solo-{i}",
                display_name=f"Bench Solo {i}",
                store_type=StoreType.CARNICERIA if i % 2 == 0 else StoreType.VERDULERIA,
                is_full_basket_chain=False,
                is_single_store=True,
            )
            for i in range(1000)
        ]
        Chain.objects.bulk_create(single_chains, batch_size=500)
        created_chain_ids = [c.id for c in single_chains]

        stores: list[Store] = []
        # 5,000 chain branches spread across AMBA
        for i in range(5000):
            lon = -58.68 + (i % 100) * 0.0052
            lat = -34.78 + (i // 100) * 0.0072
            chain = base_chains[i % len(base_chains)]
            stores.append(
                Store(
                    name=f"Bench Branch {i}",
                    slug=f"{PREFIX}branch-{i}",
                    chain_id=chain.id,
                    store_type=chain.store_type,
                    is_full_basket=chain.is_full_basket_chain,
                    address=f"Av. Bench {i}",
                    barrio="Palermo" if i % 2 == 0 else "San Martín",
                    zona_amba=ZonaAmba.CABA if i % 2 == 0 else ZonaAmba.GBA_NORTE,
                    location=Point(lon, lat, srid=4326),
                )
            )
        # 1,000 independent single-store shops
        for i in range(1000):
            lon = -58.66 + (i % 50) * 0.0095
            lat = -34.76 + (i // 50) * 0.017
            chain = single_chains[i]
            stores.append(
                Store(
                    name=f"Bench Solo Store {i}",
                    slug=f"{PREFIX}solo-store-{i}",
                    chain_id=chain.id,
                    store_type=chain.store_type,
                    is_full_basket=False,
                    address=f"Calle Solo {i}",
                    barrio="Belgrano",
                    zona_amba=ZonaAmba.CABA,
                    location=Point(lon, lat, srid=4326),
                )
            )
        Store.objects.bulk_create(stores, batch_size=1000)

        pms = list(PaymentMethod.objects.order_by("sort_order")[:5])
        banks = list(BankIssuer.objects.order_by("id")[:6])
        discounts: list[Discount] = []
        for i in range(150):
            chain = base_chains[i % len(base_chains)] if i < 90 else single_chains[i - 90]
            discounts.append(
                Discount(
                    chain_id=chain.id,
                    payment_method=pms[i % len(pms)],
                    bank_issuer=banks[i % len(banks)] if i % 3 != 0 else None,
                    benefit_type=BenefitType.CASHBACK,
                    percent_off=10 + (i % 30),
                    cap_amount_ars=5000 + (i % 6) * 5000,
                    source=DiscountSource.OFICIAL if i < 90 else DiscountSource.VECINOS,
                    external_ref=f"{PREFIX}deal-{i}",
                )
            )
        Discount.objects.bulk_create(discounts, batch_size=500)

        poly = Polygon.from_bbox((-58.44, -34.61, -58.39, -34.57))
        poly.srid = 4326
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE catalog_store")
            cursor.execute("ANALYZE catalog_discount")

            print("=== EXPLAIN ANALYZE: ST_DWithin (2.5 km) ===")
            cursor.execute(
                """
                EXPLAIN ANALYZE
                SELECT id, chain_id
                FROM catalog_store
                WHERE ST_DWithin(
                    location,
                    ST_GeogFromText('SRID=4326;POINT(-58.4106 -34.5889)'),
                    2500
                )
                """
            )
            for row in cursor.fetchall():
                print(row[0])

            print("\n=== EXPLAIN ANALYZE: ST_Intersects (bbox) ===")
            cursor.execute(
                """
                EXPLAIN ANALYZE
                SELECT id, chain_id
                FROM catalog_store
                WHERE ST_Intersects(location, ST_GeogFromWKB(%s))
                """,
                [bytes(poly.wkb)],
            )
            for row in cursor.fetchall():
                print(row[0])

        client = Client(HTTP_HOST="localhost")
        today_url = "/api/deals/today?lat=-34.5889&lng=-58.4106&radius_m=2500"
        map_url = "/api/deals/map?bbox=-58.44,-34.61,-58.39,-34.57&limit=500"

        # Warm-up
        cache.clear()
        client.get(today_url)
        client.get(map_url)

        today_uncached = _measure(client, today_url, 30, clear_cache=True)
        today_cached = _measure(client, today_url, 50, clear_cache=False)
        map_uncached = _measure(client, map_url, 30, clear_cache=True)
        map_cached = _measure(client, map_url, 50, clear_cache=False)

        print("\n=== LATENCY RESULTS (6,000 synthetic AMBA stores, 150 discounts) ===")
        for label, vals in (
            ("today_uncached", today_uncached),
            ("today_cached", today_cached),
            ("map_uncached", map_uncached),
            ("map_cached", map_cached),
        ):
            print(
                f"{label:16s} median={statistics.median(vals):6.2f}ms  "
                f"p95={_percentile(vals, 95):6.2f}ms  max={max(vals):6.2f}ms"
            )
    finally:
        Discount.objects.filter(external_ref__startswith=PREFIX).delete()
        Store.objects.filter(slug__startswith=PREFIX).delete()
        if created_chain_ids:
            Chain.objects.filter(id__in=created_chain_ids).delete()
        cache.clear()


if __name__ == "__main__":
    main()
