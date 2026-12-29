from collections.abc import Iterable
from dataclasses import dataclass, field

from santoahorro_scrapers.base.client import HttpClient
from santoahorro_scrapers.base.models import ScrapedStore
from santoahorro_scrapers.seeders.osm_overpass import OsmOverpassSeeder
from santoahorro_scrapers.seeders.vtex_pickup import build_default_vtex_seeders


@dataclass
class StoreSeedBatch:
    stores: list[ScrapedStore] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)


def seed_all_amba_stores(
    *,
    sources: Iterable[str] = ("vtex", "osm"),
    chains: Iterable[str] | None = None,
    client: HttpClient | None = None,
) -> StoreSeedBatch:
    """Run VTEX pickup seeders first (rich official addresses), then OSM Overpass gap-fill."""
    requested_sources = {s.strip().lower() for s in sources}
    chain_filter = {c.strip().lower() for c in chains} if chains else None
    batch = StoreSeedBatch()

    def _run(owned: HttpClient) -> None:
        if "vtex" in requested_sources:
            for seeder in build_default_vtex_seeders():
                if chain_filter and seeder.chain_id not in chain_filter:
                    continue
                try:
                    stores = seeder.run(client=owned)
                    batch.stores.extend(stores)
                except Exception as exc:  # noqa: BLE001 — isolate per-source failure
                    batch.errors[seeder.source_key] = str(exc)

        if "osm" in requested_sources:
            osm = OsmOverpassSeeder()
            try:
                osm_stores = osm.run(client=owned)
                if chain_filter:
                    osm_stores = [s for s in osm_stores if (s.chain_id or "") in chain_filter]
                batch.stores.extend(osm_stores)
            except Exception as exc:  # noqa: BLE001 — isolate per-source failure
                batch.errors[osm.source_key] = str(exc)

    if client is not None:
        _run(client)
    else:
        with HttpClient(timeout=25.0) as owned_client:
            _run(owned_client)
    return batch
