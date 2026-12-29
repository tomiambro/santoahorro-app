import hashlib
import json
import logging
from typing import Any

from django.core.cache import cache

logger = logging.getLogger(__name__)

CATALOG_CACHE_VERSION_KEY = "catalog:zone_ver"
CATALOG_FEED_TTL_SECONDS = 180
CATALOG_META_TTL_SECONDS = 600

_GEOHASH_ALPHABET = "0123456789bcdefghjkmnpqrstuvwxyz"


def encode_geohash(lat: float, lng: float, precision: int = 6) -> str:
    """Encode WGS84 coordinates into a base32 geohash (~1.2km x 0.6km at precision 6)."""
    lat_min, lat_max = -90.0, 90.0
    lng_min, lng_max = -180.0, 180.0
    bits = (16, 8, 4, 2, 1)
    even = True
    bit_idx = 0
    ch = 0
    geohash: list[str] = []

    while len(geohash) < precision:
        if even:
            mid = (lng_min + lng_max) / 2
            if lng >= mid:
                ch |= bits[bit_idx]
                lng_min = mid
            else:
                lng_max = mid
        else:
            mid = (lat_min + lat_max) / 2
            if lat >= mid:
                ch |= bits[bit_idx]
                lat_min = mid
            else:
                lat_max = mid
        even = not even
        if bit_idx < 4:
            bit_idx += 1
        else:
            geohash.append(_GEOHASH_ALPHABET[ch])
            bit_idx = 0
            ch = 0

    return "".join(geohash)


def get_catalog_cache_version() -> int:
    """Read global catalog cache version counter incremented on ingest/mutations."""
    try:
        value = cache.get(CATALOG_CACHE_VERSION_KEY)
        if value is None:
            return 0
        return int(value)
    except Exception as exc:  # noqa: BLE001 — degrade gracefully if Valkey hiccups
        logger.warning("Failed reading catalog cache version: %s", exc)
        return 0


def build_filter_hash(parts: dict[str, Any]) -> str:
    canonical = json.dumps(parts, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def cache_get_json(key: str) -> Any | None:
    try:
        raw = cache.get(key)
        if raw is None:
            return None
        return json.loads(raw) if isinstance(raw, str) else raw
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed reading cache key %s: %s", key, exc)
        return None


def cache_set_json(key: str, payload: Any, timeout: int = CATALOG_FEED_TTL_SECONDS) -> None:
    try:
        encoded = json.dumps(payload, separators=(",", ":"), default=str)
        cache.set(key, encoded, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed writing cache key %s: %s", key, exc)
