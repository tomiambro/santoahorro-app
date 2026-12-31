import re
import time
from datetime import UTC, datetime
from typing import Any

from santoahorro_scrapers.base.client import BROWSER_LIKE_UA, HttpClient
from santoahorro_scrapers.base.models import RawPayload, ScrapedStore, StoreType
from santoahorro_scrapers.base.parsing import (
    classify_amba_location,
    normalize_chain_id,
    normalize_key,
    truncate_text,
)
from santoahorro_scrapers.base.scraper import BaseStoreSeeder

# 9 tile centers covering CABA + GBA Norte, Oeste, and Sur to bypass VTEX's per-query cap.
AMBA_TILE_COORDS: tuple[tuple[float, float], ...] = (
    (-58.3816, -34.6037),  # CABA Centro
    (-58.4565, -34.5612),  # Belgrano / Núñez
    (-58.4900, -34.6400),  # Flores / Liniers / Mataderos
    (-58.5382, -34.5754),  # San Martín
    (-58.5000, -34.5000),  # Vicente López / San Isidro
    (-58.5800, -34.4300),  # Tigre / San Fernando
    (-58.6200, -34.6500),  # Morón / La Matanza Norte
    (-58.3700, -34.6800),  # Avellaneda / Lanús
    (-58.2600, -34.7250),  # Quilmes / Lomas de Zamora corridor
)

# Third-party drop-off / parcel locker networks surfaced by VTEX pickup APIs.
_THIRD_PARTY_PICKUP_MARKERS: tuple[str, ...] = (
    "pickit",
    "punto hop",
    "andreani",
    "correo argentino",
    "oca ",
    "locker",
    "punto de retiro",
    "urbano",
    "paq.ar",
)

_DIA_RETIRO_PREFIX_RE = re.compile(r"^retiro\s+en\s+tienda\b[\s\-:]*", re.IGNORECASE)
_TRAILING_PICKUP_FLAG_RE = re.compile(r"\s+[PR]$")


class VtexPickupSeeder(BaseStoreSeeder):
    def __init__(
        self,
        *,
        chain_id: str,
        base_url: str,
        external_source: str,
        store_type: StoreType = "supermercado",
        display_name: str | None = None,
        allowed_id_prefixes: tuple[str, ...] | None = None,
        tile_coords: tuple[tuple[float, float], ...] = AMBA_TILE_COORDS,
        tile_delay_seconds: float = 0.3,
    ) -> None:
        self.chain_id = chain_id
        self.base_url = base_url.rstrip("/")
        self.external_source = external_source
        self.source_key = external_source
        self.store_type: StoreType = store_type
        self.display_name = display_name or chain_id.title()
        self.allowed_id_prefixes = (
            tuple(p.lower() for p in allowed_id_prefixes) if allowed_id_prefixes else None
        )
        self.tile_coords = tile_coords
        self.tile_delay_seconds = tile_delay_seconds

    def fetch(self, client: HttpClient) -> RawPayload:
        all_items: list[dict[str, Any]] = []
        headers = {"User-Agent": BROWSER_LIKE_UA, "Accept": "application/json"}
        for idx, (lon, lat) in enumerate(self.tile_coords):
            if idx > 0 and self.tile_delay_seconds > 0:
                time.sleep(self.tile_delay_seconds)
            url = f"{self.base_url}/api/checkout/pub/pickup-points?geoCoordinates={lon};{lat}"
            data = client.get_json(url, headers=headers)
            items = data.get("items", []) if isinstance(data, dict) else data
            if isinstance(items, list):
                all_items.extend(items)
        return RawPayload(
            source_key=self.source_key,
            fetched_at=datetime.now(tz=UTC),
            payload=all_items,
            metadata={"chain_id": self.chain_id, "tiles": len(self.tile_coords)},
        )

    def parse(self, raw: RawPayload) -> list[ScrapedStore]:
        items = raw.payload if isinstance(raw.payload, list) else []
        seen_ids: set[str] = set()
        stores: list[ScrapedStore] = []

        for entry in items:
            pickup = entry.get("pickupPoint") if isinstance(entry, dict) else None
            if not isinstance(pickup, dict):
                continue
            addr = pickup.get("address")
            if not isinstance(addr, dict):
                continue

            pickup_id = str(pickup.get("id") or "").strip()
            if self.allowed_id_prefixes and pickup_id:
                low_id = pickup_id.lower()
                if not any(low_id.startswith(prefix) for prefix in self.allowed_id_prefixes):
                    continue

            friendly_name = str(pickup.get("friendlyName") or "").strip()
            additional_info = str(pickup.get("additionalInfo") or "").strip()
            marker_haystack = normalize_key(f"{friendly_name} {additional_info}")
            if any(marker in marker_haystack for marker in _THIRD_PARTY_PICKUP_MARKERS):
                continue

            coords = addr.get("geoCoordinates")
            if not isinstance(coords, list) or len(coords) < 2:
                continue
            try:
                lon, lat = float(coords[0]), float(coords[1])
            except (TypeError, ValueError):
                continue

            ext_id = str(addr.get("addressId") or pickup_id or "").strip()
            if not ext_id or ext_id in seen_ids:
                continue

            city = str(addr.get("city") or "").strip()
            state = str(addr.get("state") or "").strip()
            suburb = str(addr.get("neighborhood") or "").strip()
            area = classify_amba_location(lat, lon, city=city, state=state, suburb=suburb)
            if area is None:
                continue
            barrio, zona_amba = area

            street = str(addr.get("street") or "").strip()
            number = str(addr.get("number") or "").strip()
            address = " ".join(part for part in (street, number) if part).strip()
            if not address:
                address = f"{friendly_name or self.display_name}, {barrio}"

            _, detected_fmt = normalize_chain_id(f"{self.chain_id} {friendly_name}")
            chain_label = self.display_name
            cleaned_name = friendly_name
            if _DIA_RETIRO_PREFIX_RE.match(cleaned_name):
                cleaned_name = _DIA_RETIRO_PREFIX_RE.sub("", cleaned_name).strip()
                cleaned_name = _TRAILING_PICKUP_FLAG_RE.sub("", cleaned_name).strip()

            if cleaned_name and normalize_key(chain_label) in normalize_key(cleaned_name):
                store_name = cleaned_name
            elif cleaned_name:
                store_name = f"{chain_label} {cleaned_name}"
            else:
                store_name = f"{chain_label} {address}"

            seen_ids.add(ext_id)
            stores.append(
                ScrapedStore(
                    external_source=self.external_source,
                    external_id=truncate_text(ext_id, 120),
                    name=truncate_text(store_name, 160),
                    chain_id=self.chain_id,
                    store_format=detected_fmt,
                    store_type=self.store_type,
                    is_full_basket=(self.store_type != "farmacia"),
                    address=truncate_text(address, 240),
                    barrio=barrio,
                    zona_amba=zona_amba,
                    latitude=lat,
                    longitude=lon,
                )
            )
        return stores


def build_default_vtex_seeders() -> list[VtexPickupSeeder]:
    return [
        VtexPickupSeeder(
            chain_id="carrefour",
            base_url="https://www.carrefour.com.ar",
            external_source="vtex_carrefour",
            store_type="supermercado",
            display_name="Carrefour",
        ),
        VtexPickupSeeder(
            chain_id="dia",
            base_url="https://diaonline.supermercadosdia.com.ar",
            external_source="vtex_dia",
            store_type="supermercado",
            display_name="Día",
        ),
        VtexPickupSeeder(
            chain_id="farmacity",
            base_url="https://www.farmacity.com",
            external_source="vtex_farmacity",
            store_type="farmacia",
            display_name="Farmacity",
            # Exclude 1_* PICKIT drop-off kiosks and Simplicity sister-brand locations.
            allowed_id_prefixes=("farmacityarsuc",),
        ),
    ]
