from uuid import UUID

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from ninja import Query, Router, Status

from apps.catalog.amba_barrios import lookup_amba_barrio
from apps.catalog.schemas import (
    CatalogMetaResponse,
    ErrorResponse,
    MapDealsResponse,
    PaymentOptionsResponse,
    StoreDetailResponse,
    TodayDealsResponse,
)
from apps.catalog.services.cache import (
    CATALOG_FEED_TTL_SECONDS,
    CATALOG_META_TTL_SECONDS,
    build_filter_hash,
    cache_get_json,
    cache_set_json,
    encode_geohash,
    get_catalog_cache_version,
)
from apps.catalog.services.queries import (
    overlay_viewer_votes,
    parse_bbox,
    parse_categories_filter,
    parse_channel_filter,
    parse_payment_filters,
    query_catalog_meta,
    query_map_deals,
    query_payment_options,
    query_store_detail,
    query_today_deals,
    resolve_effective_day_and_date,
)
from apps.core.network import get_client_ip
from apps.core.ratelimit import check_rate_limit

router = Router(tags=["catalog"])

_PUBLIC_FEED_CC = "public, max-age=60, stale-while-revalidate=120"
_PUBLIC_META_CC = "public, max-age=300, stale-while-revalidate=600"
_PRIVATE_CC = "private, max-age=30"


def _apply_cache_headers(
    response: HttpResponse,
    *,
    has_session_cookie: bool,
    public_cc: str = _PUBLIC_FEED_CC,
) -> None:
    if has_session_cookie:
        response["Cache-Control"] = _PRIVATE_CC
        response["Vary"] = "Cookie"
    else:
        response["Cache-Control"] = public_cc


def _enforce_rate_limit(request: HttpRequest, response: HttpResponse) -> Status | None:
    client_id = get_client_ip(request) or "anonymous"
    rl = check_rate_limit(
        scope="catalog_read",
        identifier=client_id,
        limit=settings.CATALOG_READ_RATE_LIMIT,
        window_seconds=60,
    )
    if not rl.allowed:
        response["Retry-After"] = str(rl.retry_after)
        return Status(
            429,
            ErrorResponse(detail="Too many requests. Please wait a moment and try again."),
        )
    return None


def _validate_lat_lng(lat: float | None, lng: float | None) -> tuple[float, float] | None:
    if lat is None and lng is None:
        return None
    if lat is None or lng is None:
        raise ValueError("Both lat and lng must be provided together.")
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        raise ValueError("lat/lng coordinates are out of range.")
    return lat, lng


@router.get("/catalog/meta", response=CatalogMetaResponse)
def catalog_meta(request: HttpRequest, response: HttpResponse):
    has_session_cookie = settings.SESSION_COOKIE_NAME in request.COOKIES
    ver = get_catalog_cache_version()
    cache_key = f"catalog:meta:v1:{ver}"
    payload = cache_get_json(cache_key)
    if payload is None:
        payload = query_catalog_meta()
        cache_set_json(cache_key, payload, timeout=CATALOG_META_TTL_SECONDS)
    _apply_cache_headers(response, has_session_cookie=has_session_cookie, public_cc=_PUBLIC_META_CC)
    return payload


@router.get("/catalog/payment-options", response=PaymentOptionsResponse)
def catalog_payment_options(request: HttpRequest, response: HttpResponse):
    has_session_cookie = settings.SESSION_COOKIE_NAME in request.COOKIES
    ver = get_catalog_cache_version()
    cache_key = f"catalog:payment_options:v1:{ver}"
    payload = cache_get_json(cache_key)
    if payload is None:
        payload = query_payment_options()
        cache_set_json(cache_key, payload, timeout=CATALOG_META_TTL_SECONDS)
    _apply_cache_headers(response, has_session_cookie=has_session_cookie, public_cc=_PUBLIC_META_CC)
    return payload


@router.get(
    "/deals/today",
    response={200: TodayDealsResponse, 422: ErrorResponse, 429: ErrorResponse},
)
def deals_today(
    request: HttpRequest,
    response: HttpResponse,
    lat: float | None = Query(None),
    lng: float | None = Query(None),
    barrio: str | None = Query(None),
    radius_m: int = Query(2500, ge=100, le=10000),
    day: int | None = Query(None, ge=0, le=6),
    methods: str | None = Query(None),
    pairs: str | None = Query(None),
    channel: str | None = Query(None),
    limit: int = Query(6, ge=1, le=50),
):
    rate_err = _enforce_rate_limit(request, response)
    if rate_err is not None:
        return rate_err

    has_session_cookie = settings.SESSION_COOKIE_NAME in request.COOKIES
    try:
        coords = _validate_lat_lng(lat, lng)
        resolved_barrio: str | None = None
        if coords is not None:
            resolved_lat, resolved_lng = coords
            if barrio:
                entry = lookup_amba_barrio(barrio)
                resolved_barrio = entry.slug if entry else None
        elif barrio:
            entry = lookup_amba_barrio(barrio)
            if entry is None:
                return Status(422, ErrorResponse(detail=f"Unknown AMBA barrio: {barrio!r}."))
            resolved_lat, resolved_lng = entry.lat, entry.lng
            resolved_barrio = entry.slug
        else:
            return Status(
                422,
                ErrorResponse(detail="Provide either lat & lng or a valid AMBA barrio."),
            )

        effective_day, effective_date, weekday_bit = resolve_effective_day_and_date(day)
        payment_filters = parse_payment_filters(methods, pairs)
        normalized_channel = parse_channel_filter(channel)
    except ValueError as exc:
        return Status(422, ErrorResponse(detail=str(exc)))

    ver = get_catalog_cache_version()
    cell = encode_geohash(resolved_lat, resolved_lng, precision=6)
    filter_hash = build_filter_hash(
        {
            "barrio": resolved_barrio,
            "payments": payment_filters,
            "channel": normalized_channel,
        }
    )
    cache_key = (
        f"today:v1:{ver}:{cell}:{effective_date.isoformat()}:{radius_m}:{limit}:{filter_hash}"
    )

    payload = cache_get_json(cache_key)
    if payload is None:
        payload = query_today_deals(
            lat=resolved_lat,
            lng=resolved_lng,
            barrio=resolved_barrio,
            radius_m=radius_m,
            effective_day=effective_day,
            effective_date=effective_date,
            weekday_bit=weekday_bit,
            payment_filters=payment_filters,
            channel=normalized_channel,
            limit=limit,
        )
        cache_set_json(cache_key, payload, timeout=CATALOG_FEED_TTL_SECONDS)

    _apply_cache_headers(response, has_session_cookie=has_session_cookie)
    return payload


@router.get(
    "/deals/map",
    response={200: MapDealsResponse, 422: ErrorResponse, 429: ErrorResponse},
)
def deals_map(
    request: HttpRequest,
    response: HttpResponse,
    bbox: str | None = Query(None),
    lat: float | None = Query(None),
    lng: float | None = Query(None),
    radius_m: int = Query(2500, ge=100, le=10000),
    day: int | None = Query(None, ge=0, le=6),
    methods: str | None = Query(None),
    pairs: str | None = Query(None),
    channel: str | None = Query(None),
    categories: str | None = Query(None),
    limit: int = Query(500, ge=1, le=500),
):
    rate_err = _enforce_rate_limit(request, response)
    if rate_err is not None:
        return rate_err

    has_session_cookie = settings.SESSION_COOKIE_NAME in request.COOKIES
    try:
        bbox_tuple = parse_bbox(bbox) if bbox else None
        coords = _validate_lat_lng(lat, lng) if bbox_tuple is None else None
        if bbox_tuple is None and coords is None:
            return Status(
                422,
                ErrorResponse(detail="Provide either bbox or lat & lng coordinates."),
            )
        effective_day, effective_date, weekday_bit = resolve_effective_day_and_date(day)
        payment_filters = parse_payment_filters(methods, pairs)
        normalized_channel = parse_channel_filter(channel)
        category_filters = parse_categories_filter(categories)
    except ValueError as exc:
        return Status(422, ErrorResponse(detail=str(exc)))

    ver = get_catalog_cache_version()
    if bbox_tuple is not None:
        west, south, east, north = bbox_tuple
        area_key = f"bb:{round(west, 3)},{round(south, 3)},{round(east, 3)},{round(north, 3)}"
    elif coords is not None:
        area_key = f"pt:{encode_geohash(coords[0], coords[1], precision=6)}:{radius_m}"
    else:
        return Status(
            422,
            ErrorResponse(detail="Provide either bbox or lat & lng coordinates."),
        )

    filter_hash = build_filter_hash(
        {
            "payments": payment_filters,
            "channel": normalized_channel,
            "categories": category_filters,
            "limit": limit,
        }
    )
    cache_key = f"map:v1:{ver}:{area_key}:{effective_date.isoformat()}:{filter_hash}"

    payload = cache_get_json(cache_key)
    if payload is None:
        payload = query_map_deals(
            bbox_tuple=bbox_tuple,
            lat=coords[0] if coords is not None else None,
            lng=coords[1] if coords is not None else None,
            radius_m=radius_m,
            effective_day=effective_day,
            effective_date=effective_date,
            weekday_bit=weekday_bit,
            payment_filters=payment_filters,
            channel=normalized_channel,
            categories=category_filters,
            limit=limit,
        )
        cache_set_json(cache_key, payload, timeout=CATALOG_FEED_TTL_SECONDS)

    _apply_cache_headers(response, has_session_cookie=has_session_cookie)
    return payload


@router.get(
    "/stores/{store_id}",
    response={200: StoreDetailResponse, 404: ErrorResponse, 422: ErrorResponse, 429: ErrorResponse},
)
def store_detail(
    request: HttpRequest,
    response: HttpResponse,
    store_id: UUID,
    lat: float | None = Query(None),
    lng: float | None = Query(None),
    day: int | None = Query(None, ge=0, le=6),
    methods: str | None = Query(None),
    pairs: str | None = Query(None),
    channel: str | None = Query(None),
):
    rate_err = _enforce_rate_limit(request, response)
    if rate_err is not None:
        return rate_err

    has_session_cookie = settings.SESSION_COOKIE_NAME in request.COOKIES
    try:
        coords = _validate_lat_lng(lat, lng)
        _, effective_date, weekday_bit = resolve_effective_day_and_date(day)
        payment_filters = parse_payment_filters(methods, pairs)
        normalized_channel = parse_channel_filter(channel)
    except ValueError as exc:
        return Status(422, ErrorResponse(detail=str(exc)))

    ver = get_catalog_cache_version()
    coord_key = (
        encode_geohash(coords[0], coords[1], precision=6) if coords is not None else "nocoord"
    )
    filter_hash = build_filter_hash(
        {
            "payments": payment_filters,
            "channel": normalized_channel,
        }
    )
    cache_key = f"store:v1:{ver}:{store_id}:{coord_key}:{effective_date.isoformat()}:{filter_hash}"

    payload = cache_get_json(cache_key)
    if payload is None:
        payload = query_store_detail(
            store_id,
            lat=coords[0] if coords is not None else None,
            lng=coords[1] if coords is not None else None,
            effective_date=effective_date,
            weekday_bit=weekday_bit,
            payment_filters=payment_filters,
            channel=normalized_channel,
        )
        if payload is None:
            return Status(404, ErrorResponse(detail="Store not found."))
        cache_set_json(cache_key, payload, timeout=CATALOG_FEED_TTL_SECONDS)

    # Check auth only when a session cookie exists so anonymous requests never emit Vary: Cookie.
    if has_session_cookie and request.user.is_authenticated:
        payload = overlay_viewer_votes(payload, request.user.id)

    _apply_cache_headers(response, has_session_cookie=has_session_cookie)
    return payload
