from collections.abc import Iterable
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator

PaymentMethodId = Literal[
    "efectivo",
    "transferencia",
    "modo",
    "mercado_pago",
    "cuenta_dni",
    "debito",
    "credito",
    "nfc",
]

CategorySlug = Literal[
    "carnes",
    "frutas_verduras",
    "almacen",
    "lacteos_fiambres",
    "panaderia",
    "dietetica",
    "limpieza_higiene",
    "farmacia",
]

StoreType = Literal[
    "supermercado",
    "chino",
    "almacen",
    "verduleria",
    "carniceria",
    "panaderia",
    "dietetica",
    "farmacia",
]

ZonaAmba = Literal["caba", "gba_norte", "gba_oeste", "gba_sur"]
BenefitType = Literal["cashback", "instant_discount", "installments"]
CapPeriod = Literal["por_compra", "diario", "semanal", "mensual", "sin_tope"]
PromoChannel = Literal["instore", "online", "both"]
Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

ALL_DAYS_MASK = 0b1111111
_WEEKDAY_BITS: dict[Weekday, int] = {
    "mon": 1 << 0,
    "tue": 1 << 1,
    "wed": 1 << 2,
    "thu": 1 << 3,
    "fri": 1 << 4,
    "sat": 1 << 5,
    "sun": 1 << 6,
}


def weekdays_to_mask(days: Iterable[Weekday]) -> int:
    """Convert weekday slugs (mon..sun) into the 7-bit mask used by backend Discount."""
    mask = 0
    for day in days:
        mask |= _WEEKDAY_BITS[day]
    return mask


class RawPayload(BaseModel):
    source_key: str = Field(min_length=1, max_length=64)
    fetched_at: datetime
    payload: Any
    metadata: dict[str, Any] = Field(default_factory=dict)


class ScrapedStore(BaseModel):
    external_source: str = Field(min_length=1, max_length=40)
    external_id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=160)
    chain_id: str | None = Field(default=None, max_length=64)
    store_format: str = Field(default="", max_length=60)
    store_type: StoreType = "supermercado"
    is_full_basket: bool | None = None
    address: str = Field(min_length=1, max_length=240)
    barrio: str = Field(min_length=1, max_length=100)
    zona_amba: ZonaAmba
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    google_maps_url: str = Field(default="", max_length=500)


class ScrapedDiscount(BaseModel):
    external_ref: str = Field(min_length=1, max_length=160)
    source: Literal["oficial"] = "oficial"
    source_url: HttpUrl

    # Targeting (at least one of chain_id, store_external_id, or store_type_filter required)
    chain_id: str | None = Field(default=None, max_length=64)
    store_external_source: str | None = Field(default=None, max_length=40)
    store_external_id: str | None = Field(default=None, max_length=120)
    store_format_filter: list[str] | None = None
    store_type_filter: list[StoreType] | None = None
    zona_amba_filter: list[ZonaAmba] | None = None

    # 2-level payment model
    payment_method_id: PaymentMethodId
    bank_issuer_id: str | None = Field(default=None, max_length=40)
    bank_bcra_code: str | None = Field(default=None, max_length=8)
    bank_modo_hub_id: str | None = Field(default=None, max_length=40)
    bank_name: str | None = Field(default=None, max_length=80)

    # Benefit & schedule
    benefit_type: BenefitType = "cashback"
    percent_off: int | None = Field(default=None, ge=1, le=100)
    installments_count: int | None = Field(default=None, ge=1, le=36)
    cap_amount_ars: int | None = Field(default=None, gt=0)
    cap_period: CapPeriod | None = None
    unified_cap_group: str = Field(default="", max_length=80)
    channel: PromoChannel = "instore"
    valid_days_mask: int = Field(default=ALL_DAYS_MASK, ge=1, le=ALL_DAYS_MASK)
    valid_from: date | None = None
    valid_until: date | None = None
    applicable_categories: list[CategorySlug] | None = None
    excluded_categories: list[CategorySlug] = Field(default_factory=list)
    is_stackable: bool | None = None
    card_scope: str = Field(default="", max_length=120)
    eligibility_note: str = Field(default="", max_length=160)
    conditions: str = Field(default="", max_length=280)

    @model_validator(mode="after")
    def validate_benefit_and_target(self) -> "ScrapedDiscount":
        if self.benefit_type == "installments":
            if not self.installments_count:
                raise ValueError("installments promos require installments_count >= 1")
        elif self.percent_off is None:
            raise ValueError("cashback and instant_discount promos require percent_off")

        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("valid_until must be on or after valid_from")

        if not (self.chain_id or self.store_external_id or self.store_type_filter):
            raise ValueError(
                "ScrapedDiscount must target chain_id, store_external_id, or store_type_filter"
            )
        return self


ScrapedDeal = ScrapedDiscount
