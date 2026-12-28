from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl

PaymentMethod = Literal[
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
    "frutas_y_verduras",
    "almacen_y_despensa",
    "lacteos_y_fiambres",
    "panaderia",
    "dietetica_y_saludables",
    "limpieza_e_higiene",
    "farmacia",
]

Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class ScrapedStore(BaseModel):
    external_id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=160)
    chain_slug: str | None = Field(default=None, max_length=80)
    is_full_basket: bool = False
    address: str = Field(min_length=1, max_length=240)
    neighborhood: str = Field(min_length=1, max_length=100)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)


class ScrapedDeal(BaseModel):
    external_id: str = Field(min_length=1, max_length=120)
    source: Literal["oficial"] = "oficial"
    source_url: HttpUrl
    store_external_id: str | None = None
    chain_slug: str | None = None
    discount_percent: int = Field(gt=0, le=100)
    payment_method: PaymentMethod
    bank_issuer: str | None = Field(default=None, max_length=80)
    reimbursement_cap_ars: Decimal | None = Field(default=None, gt=0)
    valid_days: list[Weekday] = Field(min_length=1)
    valid_from: date | None = None
    valid_until: date | None = None
    applicable_categories: list[CategorySlug] = Field(default_factory=list)
    excluded_categories: list[CategorySlug] = Field(default_factory=list)
    conditions_text: str = Field(default="", max_length=500)
