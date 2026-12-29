from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

from santoahorro_scrapers.base.client import DEFAULT_USER_AGENT, HttpClient
from santoahorro_scrapers.base.models import RawPayload, ScrapedStore, StoreType
from santoahorro_scrapers.base.parsing import (
    classify_amba_location,
    match_osm_chain,
    truncate_text,
)
from santoahorro_scrapers.base.scraper import BaseStoreSeeder

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
AMBA_BBOX = "-34.95,-58.95,-34.35,-58.15"

_CHAIN_NAME_RE = (
    r"Carrefour|Coto|Jumbo|Disco|Vea|ChangoM|Makro|"
    r"^D[ií]a($|[%\s])|^Supermercados? D[ií]a|^Super D[ií]a|^Market D[ií]a|^Maxi D[ií]a"
)

OVERPASS_QUERY = f"""
[out:json][timeout:60];
(
  nwr["shop"~"supermarket|convenience|department_store"]["name"~"{_CHAIN_NAME_RE}",i]({AMBA_BBOX});
  nwr["shop"~"supermarket|convenience|department_store"]["brand"~"{_CHAIN_NAME_RE}",i]({AMBA_BBOX});
  nwr["shop"~"supermarket|convenience"]["brand:wikidata"="Q925132"]({AMBA_BBOX});
  nwr["amenity"~"pharmacy"]["name"~"Farmacity",i]({AMBA_BBOX});
  nwr["amenity"~"pharmacy"]["brand"~"Farmacity",i]({AMBA_BBOX});
  nwr["shop"~"chemist"]["name"~"Farmacity",i]({AMBA_BBOX});
);
out center tags;
""".strip()


class OsmOverpassSeeder(BaseStoreSeeder):
    source_key = "osm_overpass"

    def __init__(self, *, endpoint: str = OVERPASS_URL, query: str = OVERPASS_QUERY) -> None:
        self.endpoint = endpoint
        self.query = query

    def fetch(self, client: HttpClient) -> RawPayload:
        body = urlencode({"data": self.query})
        headers = {
            "User-Agent": DEFAULT_USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Accept": "application/json",
        }
        data = client.post_json(self.endpoint, content=body, headers=headers, timeout=60.0)
        return RawPayload(
            source_key=self.source_key,
            fetched_at=datetime.now(tz=UTC),
            payload=data,
        )

    def parse(self, raw: RawPayload) -> list[ScrapedStore]:
        elements: list[dict[str, Any]] = (
            raw.payload.get("elements", []) if isinstance(raw.payload, dict) else []
        )
        seen_ids: set[str] = set()
        stores: list[ScrapedStore] = []

        for el in elements:
            if not isinstance(el, dict):
                continue
            tags = el.get("tags") or {}
            el_type = str(el.get("type") or "").strip()
            el_id = el.get("id")
            if not el_type or el_id is None:
                continue
            ext_id = f"{el_type}/{el_id}"
            if ext_id in seen_ids:
                continue

            lat = el.get("lat")
            lon = el.get("lon")
            if lat is None or lon is None:
                center = el.get("center") or {}
                lat = center.get("lat")
                lon = center.get("lon")
            if lat is None or lon is None:
                continue
            try:
                lat_f, lon_f = float(lat), float(lon)
            except (TypeError, ValueError):
                continue

            name = str(tags.get("name") or tags.get("brand") or "").strip()
            chain_id, store_format = match_osm_chain(tags)
            if chain_id is None:
                continue

            suburb = str(tags.get("addr:suburb") or tags.get("addr:neighbourhood") or "").strip()
            city = str(tags.get("addr:city") or "").strip()
            state = str(tags.get("addr:state") or "").strip()
            area = classify_amba_location(lat_f, lon_f, city=city, state=state, suburb=suburb)
            if area is None:
                continue
            barrio, zona_amba = area

            street = str(tags.get("addr:street") or "").strip()
            housenumber = str(tags.get("addr:housenumber") or "").strip()
            address = " ".join(part for part in (street, housenumber) if part).strip()
            if not address:
                address = f"{name or chain_id.title()}, {barrio}"

            store_type: StoreType = "farmacia" if chain_id == "farmacity" else "supermercado"
            display_name = name or (
                f"{chain_id.title()} {store_format}".strip() if store_format else chain_id.title()
            )
            seen_ids.add(ext_id)
            stores.append(
                ScrapedStore(
                    external_source="osm_overpass",
                    external_id=truncate_text(ext_id, 120),
                    name=truncate_text(display_name, 160),
                    chain_id=chain_id,
                    store_format=store_format,
                    store_type=store_type,
                    is_full_basket=(store_type != "farmacia"),
                    address=truncate_text(address, 240),
                    barrio=barrio,
                    zona_amba=zona_amba,
                    latitude=lat_f,
                    longitude=lon_f,
                )
            )
        return stores
