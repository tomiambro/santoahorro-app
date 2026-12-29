from datetime import date, datetime
from uuid import UUID

from ninja import Schema


class ErrorResponse(Schema):
    detail: str


class PaymentMethodOut(Schema):
    id: str
    display_name: str
    accent_hex: str
    icon_key: str
    sort_order: int


class BankIssuerOut(Schema):
    id: str
    display_name: str
    short_name: str


class CategoryOut(Schema):
    slug: str
    label: str


class AmbaBarrioOut(Schema):
    slug: str
    label: str
    zona_amba: str
    lat: float
    lng: float


class PaymentOptionsResponse(Schema):
    payment_methods: list[PaymentMethodOut]
    bank_issuers: list[BankIssuerOut]


class CatalogMetaResponse(Schema):
    payment_methods: list[PaymentMethodOut]
    bank_issuers: list[BankIssuerOut]
    categories: list[CategoryOut]
    barrios: list[AmbaBarrioOut]


class TodayDealItem(Schema):
    discount_id: UUID
    store_id: UUID
    chain_id: str
    name: str
    chain_name: str
    branch_name: str
    store_type: str
    store_format: str
    is_full_basket: bool
    barrio: str
    zona_amba: str
    lat: float
    lng: float
    directions_url: str
    benefit_type: str
    percent_off: int | None
    installments_count: int | None
    min_purchase_ars: int | None
    payment_method_id: str
    payment_method_name: str
    bank_issuer_id: str | None
    bank_issuer_name: str | None
    accent_hex: str
    cap_amount_ars: int | None
    cap_period: str | None
    channel: str
    distance_m: int
    source: str
    extra_discounts_count: int
    branches_nearby_count: int


class CategoryWinnerItem(Schema):
    category: str
    category_label: str
    deal: TodayDealItem | None


class TodayDealsResponse(Schema):
    lat: float
    lng: float
    barrio: str | None
    radius_m: int
    day: int
    effective_date: date
    total_count: int
    limit: int
    top_deals: list[TodayDealItem]
    category_winners: list[CategoryWinnerItem]
    one_stop_best: TodayDealItem | None


class MapStorePin(Schema):
    store_id: UUID
    chain_id: str
    name: str
    chain_name: str
    store_type: str
    store_format: str
    is_full_basket: bool
    barrio: str
    zona_amba: str
    lat: float
    lng: float
    benefit_type: str
    percent_off: int | None
    installments_count: int | None
    min_purchase_ars: int | None
    payment_method_id: str
    payment_method_name: str
    bank_issuer_id: str | None
    bank_issuer_name: str | None
    accent_hex: str
    cap_amount_ars: int | None
    cap_period: str | None
    source: str
    extra_discounts_count: int


class MapDealsResponse(Schema):
    day: int
    effective_date: date
    total_count: int
    truncated: bool
    pins: list[MapStorePin]


class StoreDiscountDetail(Schema):
    id: UUID
    benefit_type: str
    percent_off: int | None
    installments_count: int | None
    min_purchase_ars: int | None
    payment_method_id: str
    payment_method_name: str
    bank_issuer_id: str | None
    bank_issuer_name: str | None
    accent_hex: str
    cap_amount_ars: int | None
    cap_period: str | None
    unified_cap_group: str
    channel: str
    valid_days_mask: int
    valid_days_label: str
    valid_from: date | None
    valid_until: date | None
    is_valid_today: bool
    applicable_categories: list[str] | None
    excluded_categories: list[str]
    is_stackable: bool | None
    card_scope: str
    eligibility_note: str
    conditions: str
    source: str
    upvotes_count: int
    downvotes_count: int
    last_validated_at: datetime | None
    viewer_vote: int | None


class NearbyBranchItem(Schema):
    store_id: UUID
    name: str
    store_format: str
    address: str
    barrio: str
    zona_amba: str
    lat: float
    lng: float
    distance_m: int | None
    directions_url: str


class StoreDetailResponse(Schema):
    id: UUID
    chain_id: str
    chain_name: str
    is_single_store: bool
    name: str
    store_type: str
    store_format: str
    is_full_basket: bool
    address: str
    barrio: str
    zona_amba: str
    lat: float
    lng: float
    google_maps_url: str
    directions_url: str
    distance_m: int | None
    discounts: list[StoreDiscountDetail]
    nearby_branches: list[NearbyBranchItem]
