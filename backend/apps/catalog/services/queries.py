import re
from collections import defaultdict
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point, Polygon
from django.contrib.gis.measure import D
from django.db.models import F, Q
from django.utils import timezone

from apps.catalog.amba_barrios import AMBA_BARRIOS
from apps.catalog.choices import (
    CategorySlug,
    DiscountSource,
    DiscountStatus,
    PromoChannel,
    format_valid_days_mask,
)
from apps.catalog.models import ARGENTINA_TZ, BankIssuer, Discount, PaymentMethod, Store
from apps.community.models import DiscountVote

_SLUG_RE = re.compile(r"^[a-z0-9_]{1,40}$")
_MAX_FILTER_TOKENS = 25
_MAX_BBOX_SPAN_DEG = 2.0
_DEFAULT_RADIUS_M = 2500
_MAX_NEARBY_BRANCHES = 10
_NEARBY_BRANCH_RADIUS_M = 5000

_CATEGORY_ORDER: tuple[tuple[str, str], ...] = tuple(CategorySlug.choices)
_VALID_CATEGORIES: frozenset[str] = frozenset(CategorySlug.values)
_VALID_CHANNELS: frozenset[str] = frozenset(PromoChannel.values)


def _format_directions_url(google_maps_url: str, lat: float, lng: float) -> str:
    if google_maps_url:
        return google_maps_url
    return f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lng:.6f}"


def resolve_effective_day_and_date(day: int | None = None) -> tuple[int, date, int]:
    """Return (weekday_0_mon, effective_date, bitmask) in America/Argentina/Buenos_Aires."""
    today_art = timezone.now().astimezone(ARGENTINA_TZ).date()
    if day is None:
        effective_day = today_art.weekday()
        effective_date = today_art
    else:
        if not 0 <= day <= 6:
            raise ValueError("day must be between 0 (Monday) and 6 (Sunday).")
        delta = (day - today_art.weekday()) % 7
        effective_day = day
        effective_date = today_art + timedelta(days=delta)
    return effective_day, effective_date, 1 << effective_day


def parse_payment_filters(
    methods: str | None = None,
    pairs: str | None = None,
) -> tuple[tuple[str, str | None], ...]:
    """Parse comma-separated `methods` (`pm`) and `pairs` (`pm` or `pm:bank`) filters."""
    tokens: set[tuple[str, str | None]] = set()

    def _add_token(raw_token: str, *, allow_colon: bool) -> None:
        item = raw_token.strip().lower()
        if not item:
            return
        if ":" in item:
            if not allow_colon:
                raise ValueError(f"Invalid method slug: {raw_token!r}.")
            parts = item.split(":")
            if len(parts) != 2 or not parts[0] or not parts[1]:
                raise ValueError(f"Invalid payment pair: {raw_token!r}.")
            pm, bank = parts
            if not _SLUG_RE.match(pm) or not _SLUG_RE.match(bank):
                raise ValueError(f"Invalid payment pair: {raw_token!r}.")
            tokens.add((pm, bank))
        else:
            if not _SLUG_RE.match(item):
                raise ValueError(f"Invalid payment method: {raw_token!r}.")
            tokens.add((item, None))

    if methods:
        for raw in methods.split(","):
            _add_token(raw, allow_colon=False)
    if pairs:
        for raw in pairs.split(","):
            _add_token(raw, allow_colon=True)

    if len(tokens) > _MAX_FILTER_TOKENS:
        raise ValueError(f"Too many payment filter tokens (max {_MAX_FILTER_TOKENS}).")

    return tuple(sorted(tokens, key=lambda pair: (pair[0], pair[1] or "")))


def parse_categories_filter(categories: str | None = None) -> tuple[str, ...]:
    if not categories:
        return ()
    parsed: set[str] = set()
    for raw in categories.split(","):
        slug = raw.strip().lower()
        if not slug:
            continue
        if slug not in _VALID_CATEGORIES:
            raise ValueError(f"Unknown category slug: {raw!r}.")
        parsed.add(slug)
    return tuple(sorted(parsed))


def parse_channel_filter(channel: str | None = None) -> str | None:
    if not channel:
        return None
    normalized = channel.strip().lower()
    if normalized not in _VALID_CHANNELS:
        raise ValueError(f"Invalid channel: {channel!r}.")
    return normalized


def parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    parts = [p.strip() for p in bbox.split(",")]
    if len(parts) != 4:
        raise ValueError("bbox must be 'west,south,east,north'.")
    try:
        west, south, east, north = (float(p) for p in parts)
    except ValueError as exc:
        raise ValueError("bbox coordinates must be valid numbers.") from exc

    if not (-180.0 <= west < east <= 180.0 and -90.0 <= south < north <= 90.0):
        raise ValueError("bbox coordinates must satisfy west < east and south < north.")
    if (east - west) > _MAX_BBOX_SPAN_DEG or (north - south) > _MAX_BBOX_SPAN_DEG:
        raise ValueError(f"bbox span must not exceed {_MAX_BBOX_SPAN_DEG:.1f} degrees.")
    return west, south, east, north


def _build_payment_q(payment_filters: tuple[tuple[str, str | None], ...]) -> Q | None:
    if not payment_filters:
        return None
    combined = Q()
    for pm, bank in payment_filters:
        if bank is None:
            combined |= Q(payment_method_id=pm)
        else:
            combined |= Q(payment_method_id=pm) & (
                Q(bank_issuer_id=bank) | Q(bank_issuer_id__isnull=True)
            )
    return combined


def _cap_sort_key(cap_amount_ars: int | None, cap_period: str | None) -> tuple[int, int]:
    if cap_period == "sin_tope":
        return (0, 0)
    if cap_amount_ars is not None:
        return (1, -cap_amount_ars)
    return (2, 0)


def _source_rank(source: str) -> int:
    return 0 if source == DiscountSource.OFICIAL else 1


def _discount_ranking_key(
    deal: dict[str, Any],
    distance_m: int,
    *,
    cap_before_distance: bool = False,
) -> tuple:
    pct_bucket = 0 if deal["percent_off"] is not None else 1
    pct_order = -(deal["percent_off"] or 0)
    inst_order = -(deal["installments_count"] or 0)
    cap_key = _cap_sort_key(deal["cap_amount_ars"], deal["cap_period"])
    src_key = _source_rank(deal["source"])
    tie = (deal["chain_id"], str(deal["id"]))
    if cap_before_distance:
        return (pct_bucket, pct_order, inst_order, cap_key, distance_m, src_key, *tie)
    return (pct_bucket, pct_order, inst_order, distance_m, cap_key, src_key, *tie)


def _effective_categories(deal: dict[str, Any], chain_default_categories: list[str]) -> set[str]:
    base = (
        set(deal["applicable_categories"])
        if deal["applicable_categories"] is not None
        else set(chain_default_categories)
    )
    return base - set(deal["excluded_categories"] or ())


def _fetch_active_discounts_by_chain(
    chain_ids: list[str] | set[str],
    *,
    effective_date: date,
    weekday_bit: int,
    payment_filters: tuple[tuple[str, str | None], ...],
    channel: str | None,
) -> dict[str, list[dict[str, Any]]]:
    if not chain_ids:
        return {}

    qs = (
        Discount.objects.filter(
            chain_id__in=chain_ids,
            status=DiscountStatus.ACTIVE,
        )
        .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=effective_date))
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=effective_date))
        .annotate(day_match=F("valid_days_mask").bitand(weekday_bit))
        .filter(day_match__gt=0)
    )

    payment_q = _build_payment_q(payment_filters)
    if payment_q is not None:
        qs = qs.filter(payment_q)

    if channel == PromoChannel.INSTORE:
        qs = qs.filter(channel__in=[PromoChannel.INSTORE, PromoChannel.BOTH])
    elif channel == PromoChannel.ONLINE:
        qs = qs.filter(channel__in=[PromoChannel.ONLINE, PromoChannel.BOTH])
    elif channel == PromoChannel.BOTH:
        qs = qs.filter(channel=PromoChannel.BOTH)

    rows = qs.values(
        "id",
        "chain_id",
        "chain__default_categories",
        "benefit_type",
        "percent_off",
        "installments_count",
        "min_purchase_ars",
        "payment_method_id",
        "payment_method__display_name",
        "payment_method__accent_hex",
        "bank_issuer_id",
        "bank_issuer__short_name",
        "cap_amount_ars",
        "cap_period",
        "channel",
        "applicable_categories",
        "excluded_categories",
        "source",
    )

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["chain_id"]].append(row)
    return grouped


def _serialize_today_deal(
    branch: dict[str, Any],
    deal: dict[str, Any],
    *,
    extra_discounts_count: int,
    branches_nearby_count: int,
) -> dict[str, Any]:
    lat = branch["location"].y
    lng = branch["location"].x
    chain_name = branch["chain__display_name"]
    branch_name = branch["name"]
    display_name = branch_name if branch["chain__is_single_store"] else chain_name
    return {
        "discount_id": str(deal["id"]),
        "store_id": str(branch["id"]),
        "chain_id": branch["chain_id"],
        "name": display_name,
        "chain_name": chain_name,
        "branch_name": branch_name,
        "store_type": branch["store_type"],
        "store_format": branch["store_format"],
        "is_full_basket": branch["is_full_basket"],
        "barrio": branch["barrio"],
        "zona_amba": branch["zona_amba"],
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "directions_url": _format_directions_url(branch["google_maps_url"], lat, lng),
        "benefit_type": deal["benefit_type"],
        "percent_off": deal["percent_off"],
        "installments_count": deal["installments_count"],
        "min_purchase_ars": deal["min_purchase_ars"],
        "payment_method_id": deal["payment_method_id"],
        "payment_method_name": deal["payment_method__display_name"],
        "bank_issuer_id": deal["bank_issuer_id"],
        "bank_issuer_name": deal["bank_issuer__short_name"],
        "accent_hex": deal["payment_method__accent_hex"],
        "cap_amount_ars": deal["cap_amount_ars"],
        "cap_period": deal["cap_period"],
        "channel": deal["channel"],
        "distance_m": int(round(branch["distance_m"])),
        "source": deal["source"],
        "extra_discounts_count": extra_discounts_count,
        "branches_nearby_count": branches_nearby_count,
    }


def query_payment_options() -> dict[str, Any]:
    payment_methods = list(
        PaymentMethod.objects.order_by("sort_order", "display_name").values(
            "id", "display_name", "accent_hex", "icon_key", "sort_order"
        )
    )
    bank_issuers = list(
        BankIssuer.objects.order_by("display_name").values("id", "display_name", "short_name")
    )
    return {
        "payment_methods": payment_methods,
        "bank_issuers": bank_issuers,
    }


def query_catalog_meta() -> dict[str, Any]:
    options = query_payment_options()
    categories = [{"slug": slug, "label": label} for slug, label in _CATEGORY_ORDER]
    barrios = [
        {
            "slug": b.slug,
            "label": b.label,
            "zona_amba": b.zona_amba,
            "lat": b.lat,
            "lng": b.lng,
        }
        for b in AMBA_BARRIOS
    ]
    return {
        **options,
        "categories": categories,
        "barrios": barrios,
    }


def query_today_deals(
    *,
    lat: float,
    lng: float,
    barrio: str | None,
    radius_m: int = _DEFAULT_RADIUS_M,
    effective_day: int,
    effective_date: date,
    weekday_bit: int,
    payment_filters: tuple[tuple[str, str | None], ...],
    channel: str | None,
    limit: int = 6,
) -> dict[str, Any]:
    user_point = Point(lng, lat, srid=4326)
    nearby_rows = (
        Store.objects.filter(location__dwithin=(user_point, D(m=radius_m)))
        .annotate(distance=Distance("location", user_point))
        .order_by("distance", "id")
        .values(
            "id",
            "chain_id",
            "chain__display_name",
            "chain__is_single_store",
            "chain__default_categories",
            "name",
            "store_type",
            "store_format",
            "is_full_basket",
            "barrio",
            "zona_amba",
            "location",
            "google_maps_url",
            "distance",
        )
    )

    closest_branch: dict[str, dict[str, Any]] = {}
    closest_full_basket_branch: dict[str, dict[str, Any]] = {}
    branch_counts: dict[str, int] = defaultdict(int)

    for row in nearby_rows:
        cid = row["chain_id"]
        row["distance_m"] = float(row["distance"].m)
        branch_counts[cid] += 1
        if cid not in closest_branch:
            closest_branch[cid] = row
        if row["is_full_basket"] and cid not in closest_full_basket_branch:
            closest_full_basket_branch[cid] = row

    discounts_by_chain = _fetch_active_discounts_by_chain(
        closest_branch.keys(),
        effective_date=effective_date,
        weekday_bit=weekday_bit,
        payment_filters=payment_filters,
        channel=channel,
    )

    ranked_chains: list[tuple[tuple, dict[str, Any]]] = []
    best_by_category: dict[str, tuple[tuple, dict[str, Any]]] = {}
    best_one_stop: tuple[tuple, dict[str, Any]] | None = None

    for cid, deals in discounts_by_chain.items():
        if not deals:
            continue
        branch = closest_branch[cid]
        dist_m = int(round(branch["distance_m"]))
        sorted_deals = sorted(deals, key=lambda d: _discount_ranking_key(d, dist_m))
        winner = sorted_deals[0]
        extra_count = max(0, len(sorted_deals) - 1)
        item = _serialize_today_deal(
            branch,
            winner,
            extra_discounts_count=extra_count,
            branches_nearby_count=branch_counts[cid],
        )
        ranked_chains.append((_discount_ranking_key(winner, dist_m), item))

        # Evaluate each deal against all 8 categories so a non-excluded promo can still win
        chain_defaults = branch["chain__default_categories"] or []
        for deal in sorted_deals:
            eff_cats = _effective_categories(deal, chain_defaults)
            sort_key = _discount_ranking_key(deal, dist_m)
            for cat in eff_cats:
                if cat not in _VALID_CATEGORIES:
                    continue
                current = best_by_category.get(cat)
                if current is None or sort_key < current[0]:
                    cat_item = _serialize_today_deal(
                        branch,
                        deal,
                        extra_discounts_count=extra_count,
                        branches_nearby_count=branch_counts[cid],
                    )
                    best_by_category[cat] = (sort_key, cat_item)

        # Section 3: full-basket stores only, ties break by cap DESC then distance ASC
        fb_branch = closest_full_basket_branch.get(cid)
        if fb_branch is not None:
            fb_dist_m = int(round(fb_branch["distance_m"]))
            fb_sorted = sorted(
                deals,
                key=lambda d: _discount_ranking_key(d, fb_dist_m, cap_before_distance=True),
            )
            fb_winner = fb_sorted[0]
            fb_key = _discount_ranking_key(fb_winner, fb_dist_m, cap_before_distance=True)
            if best_one_stop is None or fb_key < best_one_stop[0]:
                fb_item = _serialize_today_deal(
                    fb_branch,
                    fb_winner,
                    extra_discounts_count=max(0, len(fb_sorted) - 1),
                    branches_nearby_count=branch_counts[cid],
                )
                best_one_stop = (fb_key, fb_item)

    ranked_chains.sort(key=lambda pair: pair[0])
    top_deals = [item for _, item in ranked_chains[:limit]]
    category_winners = [
        {
            "category": slug,
            "category_label": label,
            "deal": best_by_category[slug][1] if slug in best_by_category else None,
        }
        for slug, label in _CATEGORY_ORDER
    ]

    return {
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "barrio": barrio,
        "radius_m": radius_m,
        "day": effective_day,
        "effective_date": effective_date.isoformat(),
        "total_count": len(ranked_chains),
        "limit": limit,
        "top_deals": top_deals,
        "category_winners": category_winners,
        "one_stop_best": best_one_stop[1] if best_one_stop is not None else None,
    }


def query_map_deals(
    *,
    bbox_tuple: tuple[float, float, float, float] | None,
    lat: float | None,
    lng: float | None,
    radius_m: int = _DEFAULT_RADIUS_M,
    effective_day: int,
    effective_date: date,
    weekday_bit: int,
    payment_filters: tuple[tuple[str, str | None], ...],
    channel: str | None,
    categories: tuple[str, ...],
    limit: int = 500,
) -> dict[str, Any]:
    if bbox_tuple is not None:
        west, south, east, north = bbox_tuple
        poly = Polygon.from_bbox((west, south, east, north))
        poly.srid = 4326
        center = Point((west + east) / 2.0, (south + north) / 2.0, srid=4326)
        store_qs = Store.objects.filter(location__intersects=poly)
    elif lat is not None and lng is not None:
        center = Point(lng, lat, srid=4326)
        store_qs = Store.objects.filter(location__dwithin=(center, D(m=radius_m)))
    else:
        raise ValueError("Provide either bbox_tuple or lat & lng coordinates.")

    stores = list(
        store_qs.annotate(distance=Distance("location", center))
        .order_by("distance", "id")
        .values(
            "id",
            "chain_id",
            "chain__display_name",
            "chain__is_single_store",
            "chain__default_categories",
            "name",
            "store_type",
            "store_format",
            "is_full_basket",
            "barrio",
            "zona_amba",
            "location",
        )
    )

    chain_ids = {s["chain_id"] for s in stores}
    discounts_by_chain = _fetch_active_discounts_by_chain(
        chain_ids,
        effective_date=effective_date,
        weekday_bit=weekday_bit,
        payment_filters=payment_filters,
        channel=channel,
    )

    categories_set = set(categories)
    winner_by_chain: dict[str, tuple[dict[str, Any], int]] = {}
    for cid, deals in discounts_by_chain.items():
        if categories_set:
            deals = [
                d
                for d in deals
                if _effective_categories(d, d["chain__default_categories"] or []) & categories_set
            ]
        if not deals:
            continue
        sorted_deals = sorted(deals, key=lambda d: _discount_ranking_key(d, 0))
        winner_by_chain[cid] = (sorted_deals[0], max(0, len(sorted_deals) - 1))

    pins: list[dict[str, Any]] = []
    total_matching = 0
    for s in stores:
        entry = winner_by_chain.get(s["chain_id"])
        if entry is None:
            continue
        total_matching += 1
        if len(pins) >= limit:
            continue
        winner, extra_count = entry
        s_lat = s["location"].y
        s_lng = s["location"].x
        chain_name = s["chain__display_name"]
        pins.append(
            {
                "store_id": str(s["id"]),
                "chain_id": s["chain_id"],
                "name": s["name"] if s["chain__is_single_store"] else chain_name,
                "chain_name": chain_name,
                "store_type": s["store_type"],
                "store_format": s["store_format"],
                "is_full_basket": s["is_full_basket"],
                "barrio": s["barrio"],
                "zona_amba": s["zona_amba"],
                "lat": round(s_lat, 6),
                "lng": round(s_lng, 6),
                "benefit_type": winner["benefit_type"],
                "percent_off": winner["percent_off"],
                "installments_count": winner["installments_count"],
                "min_purchase_ars": winner["min_purchase_ars"],
                "payment_method_id": winner["payment_method_id"],
                "payment_method_name": winner["payment_method__display_name"],
                "bank_issuer_id": winner["bank_issuer_id"],
                "bank_issuer_name": winner["bank_issuer__short_name"],
                "accent_hex": winner["payment_method__accent_hex"],
                "cap_amount_ars": winner["cap_amount_ars"],
                "cap_period": winner["cap_period"],
                "source": winner["source"],
                "extra_discounts_count": extra_count,
            }
        )

    return {
        "day": effective_day,
        "effective_date": effective_date.isoformat(),
        "total_count": total_matching,
        "truncated": total_matching > limit,
        "pins": pins,
    }


def query_store_detail(
    store_id: UUID,
    *,
    lat: float | None = None,
    lng: float | None = None,
    effective_date: date,
    weekday_bit: int,
    payment_filters: tuple[tuple[str, str | None], ...],
    channel: str | None = None,
) -> dict[str, Any] | None:
    store_qs = Store.objects.select_related("chain").filter(id=store_id)
    user_point = Point(lng, lat, srid=4326) if lat is not None and lng is not None else None
    if user_point is not None:
        store_qs = store_qs.annotate(distance=Distance("location", user_point))
    store = store_qs.first()
    if store is None:
        return None

    discount_qs = (
        Discount.objects.filter(chain_id=store.chain_id, status=DiscountStatus.ACTIVE)
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=effective_date))
        .select_related("payment_method", "bank_issuer")
    )
    payment_q = _build_payment_q(payment_filters)
    if payment_q is not None:
        discount_qs = discount_qs.filter(payment_q)
    if channel == PromoChannel.INSTORE:
        discount_qs = discount_qs.filter(channel__in=[PromoChannel.INSTORE, PromoChannel.BOTH])
    elif channel == PromoChannel.ONLINE:
        discount_qs = discount_qs.filter(channel__in=[PromoChannel.ONLINE, PromoChannel.BOTH])
    elif channel == PromoChannel.BOTH:
        discount_qs = discount_qs.filter(channel=PromoChannel.BOTH)

    discount_items: list[dict[str, Any]] = []
    for d in discount_qs:
        in_date_range = (d.valid_from is None or d.valid_from <= effective_date) and (
            d.valid_until is None or d.valid_until >= effective_date
        )
        is_valid_today = in_date_range and bool(d.valid_days_mask & weekday_bit)
        discount_items.append(
            {
                "id": str(d.id),
                "benefit_type": d.benefit_type,
                "percent_off": d.percent_off,
                "installments_count": d.installments_count,
                "min_purchase_ars": d.min_purchase_ars,
                "payment_method_id": d.payment_method_id,
                "payment_method_name": d.payment_method.display_name,
                "bank_issuer_id": d.bank_issuer_id,
                "bank_issuer_name": d.bank_issuer.short_name if d.bank_issuer else None,
                "accent_hex": d.payment_method.accent_hex,
                "cap_amount_ars": d.cap_amount_ars,
                "cap_period": d.cap_period,
                "unified_cap_group": d.unified_cap_group,
                "channel": d.channel,
                "valid_days_mask": d.valid_days_mask,
                "valid_days_label": format_valid_days_mask(d.valid_days_mask),
                "valid_from": d.valid_from.isoformat() if d.valid_from else None,
                "valid_until": d.valid_until.isoformat() if d.valid_until else None,
                "is_valid_today": is_valid_today,
                "applicable_categories": d.applicable_categories,
                "excluded_categories": list(d.excluded_categories or ()),
                "is_stackable": d.is_stackable,
                "card_scope": d.card_scope,
                "eligibility_note": d.eligibility_note,
                "conditions": d.conditions,
                "source": d.source,
                "upvotes_count": d.upvotes_count,
                "downvotes_count": d.downvotes_count,
                "last_validated_at": (
                    d.last_validated_at.isoformat() if d.last_validated_at else None
                ),
                "viewer_vote": None,
            }
        )

    discount_items.sort(
        key=lambda item: (
            not item["is_valid_today"],
            0 if item["percent_off"] is not None else 1,
            -(item["percent_off"] or 0),
            -(item["installments_count"] or 0),
            _cap_sort_key(item["cap_amount_ars"], item["cap_period"]),
            _source_rank(item["source"]),
            item["id"],
        )
    )

    nearby_branches: list[dict[str, Any]] = []
    if not store.chain.is_single_store:
        ref_point = user_point if user_point is not None else store.location
        sibling_qs = (
            Store.objects.filter(chain_id=store.chain_id)
            .exclude(id=store.id)
            .filter(location__dwithin=(ref_point, D(m=_NEARBY_BRANCH_RADIUS_M)))
            .annotate(distance=Distance("location", ref_point))
            .order_by("distance", "id")[:_MAX_NEARBY_BRANCHES]
        )
        for sib in sibling_qs:
            sib_lat = sib.location.y
            sib_lng = sib.location.x
            nearby_branches.append(
                {
                    "store_id": str(sib.id),
                    "name": sib.name,
                    "store_format": sib.store_format,
                    "address": sib.address,
                    "barrio": sib.barrio,
                    "zona_amba": sib.zona_amba,
                    "lat": round(sib_lat, 6),
                    "lng": round(sib_lng, 6),
                    "distance_m": int(round(sib.distance.m)),
                    "directions_url": _format_directions_url(sib.google_maps_url, sib_lat, sib_lng),
                }
            )

    s_lat = store.location.y
    s_lng = store.location.x
    store_distance_m = int(round(store.distance.m)) if user_point is not None else None
    return {
        "id": str(store.id),
        "chain_id": store.chain_id,
        "chain_name": store.chain.display_name,
        "is_single_store": store.chain.is_single_store,
        "name": store.name,
        "store_type": store.store_type,
        "store_format": store.store_format,
        "is_full_basket": store.is_full_basket,
        "address": store.address,
        "barrio": store.barrio,
        "zona_amba": store.zona_amba,
        "lat": round(s_lat, 6),
        "lng": round(s_lng, 6),
        "google_maps_url": store.google_maps_url,
        "directions_url": _format_directions_url(store.google_maps_url, s_lat, s_lng),
        "distance_m": store_distance_m,
        "discounts": discount_items,
        "nearby_branches": nearby_branches,
    }


def overlay_viewer_votes(payload: dict[str, Any], user_id: Any) -> dict[str, Any]:
    """Attach viewer_vote values onto a copy of cached store-detail discounts."""
    discount_ids = [item["id"] for item in payload.get("discounts", ())]
    if not discount_ids:
        return payload
    votes = {
        str(d_id): vote
        for d_id, vote in DiscountVote.objects.filter(
            user_id=user_id,
            discount_id__in=discount_ids,
        ).values_list("discount_id", "vote")
    }
    return {
        **payload,
        "discounts": [
            {**item, "viewer_vote": votes.get(item["id"])} for item in payload["discounts"]
        ],
    }
