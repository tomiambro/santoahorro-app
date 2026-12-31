import re
from datetime import UTC, date, datetime
from typing import Any

from santoahorro_scrapers.base.client import HttpClient
from santoahorro_scrapers.base.models import (
    ALL_DAYS_MASK,
    BenefitType,
    RawPayload,
    ScrapedDiscount,
    StoreType,
)
from santoahorro_scrapers.base.parsing import (
    ARGENTINA_TZ,
    clean_text,
    normalize_key,
    parse_cap_ars,
    parse_eligibility_note,
    parse_excluded_categories,
    parse_is_stackable,
    parse_min_purchase_ars,
    parse_spanish_weekdays,
    today_argentina,
)
from santoahorro_scrapers.base.scraper import BaseScraper

CUENTA_DNI_BASE = "https://www.bancoprovincia.com.ar/cuentadni/Home/GetBeneficioByRubro"
CUENTA_DNI_PAGE_URL = "https://www.bancoprovincia.com.ar/cuentadni/beneficios"

_IRRELEVANT_TERMS = (
    "prueba",
    "garrafa",
    "mascota",
    "veterinari",
    "facu",
    "universidad",
    "libreria",
    "espectaculo",
    "cine",
    "teatro",
    "balneario",
    "gastronomia",
    "restaurante",
    "heladeri",
    "combustible",
    "estacionamiento",
    "gimnasio",
)


def _parse_ms_date(value: Any) -> date | None:
    if not value:
        return None
    m = re.search(r"(-?\d+)", str(value))
    if not m:
        return None
    ms = int(m.group(1))
    return datetime.fromtimestamp(ms / 1000, tz=UTC).astimezone(ARGENTINA_TZ).date()


def _infer_store_types(norm_text: str) -> list[StoreType] | None:
    if any(k in norm_text for k in ("carniceri", "granj", "pescaderi")):
        return ["carniceria"]
    if "verduleria" in norm_text or "feria" in norm_text or "mercado" in norm_text:
        return ["verduleria", "almacen"]
    if "supermercado" in norm_text:
        return ["supermercado"]
    if "farmacia" in norm_text:
        return ["farmacia"]
    if "panaderia" in norm_text:
        return ["panaderia"]
    if "comercio" in norm_text or "alimento" in norm_text or "barrio" in norm_text:
        return ["almacen", "chino", "verduleria", "panaderia", "carniceria"]
    return None


class CuentaDniScraper(BaseScraper):
    source_key = "cuenta_dni"

    def __init__(self, *, rubros: tuple[int, ...] = (1, 2)) -> None:
        self.rubros = rubros

    def fetch(self, client: HttpClient) -> RawPayload:
        rows: list[dict[str, Any]] = []
        for rubro in self.rubros:
            data = client.get_json(f"{CUENTA_DNI_BASE}?idRubro={rubro}")
            items = data if isinstance(data, list) else data.get("Entity", [])
            if isinstance(items, list):
                rows.extend(r for r in items if isinstance(r, dict))
        return RawPayload(
            source_key=self.source_key,
            fetched_at=datetime.now(tz=UTC),
            payload=rows,
        )

    def parse(self, raw: RawPayload) -> list[ScrapedDiscount]:
        rows = raw.payload if isinstance(raw.payload, list) else []
        today = today_argentina()
        deals: list[ScrapedDiscount] = []
        seen_refs: set[str] = set()

        for row in rows:
            if not isinstance(row, dict):
                continue
            if row.get("oculto") in (1, True, "1", "true"):
                continue

            row_id = row.get("id")
            if row_id is None:
                continue
            ext_ref = f"cuentadni:{row_id}"
            if ext_ref in seen_refs:
                continue

            title = str(row.get("titulo") or "").strip()
            subtitle = str(row.get("subtitulo") or "").strip()
            bajada = str(row.get("bajada") or "").strip()
            legal = str(row.get("legal") or "").strip()
            combined = f"{title} {subtitle} {bajada} {legal}"
            norm = normalize_key(combined)

            if any(term in norm for term in _IRRELEVANT_TERMS):
                continue

            valid_from = _parse_ms_date(row.get("fecha_desde"))
            valid_until = _parse_ms_date(row.get("fecha_hasta"))
            if valid_until and valid_until < today:
                continue
            if valid_from and valid_until and valid_until < valid_from:
                valid_from = None

            pct_raw = row.get("porcentaje")
            try:
                pct_val = int(float(pct_raw)) if pct_raw is not None else 0
            except (TypeError, ValueError):
                pct_val = 0

            is_installments = (
                "cuotas sin interes" in norm or "tarjetea con cuenta dni" in norm
            ) and pct_val <= 12

            benefit_type: BenefitType = "cashback"
            percent_off: int | None = None
            installments_count: int | None = None

            if is_installments:
                if pct_val < 1:
                    continue
                benefit_type = "installments"
                installments_count = pct_val
            else:
                if not (1 <= pct_val <= 100):
                    continue
                percent_off = pct_val

            store_types = _infer_store_types(norm)
            if not store_types:
                continue

            valid_days_mask = (
                parse_spanish_weekdays(f"{subtitle} {bajada} {legal}") or ALL_DAYS_MASK
            )
            cap_amount_ars, cap_period = parse_cap_ars(f"{bajada} {legal}")
            unified_group = ""
            if "tope de reintegro unificado" in norm:
                unified_group = f"cuenta_dni_{cap_period or 'semanal'}"

            seen_refs.add(ext_ref)
            deals.append(
                ScrapedDiscount(
                    external_ref=ext_ref,
                    source="oficial",
                    source_url=CUENTA_DNI_PAGE_URL,
                    store_type_filter=store_types,
                    payment_method_id="cuenta_dni",
                    bank_issuer_id="provincia",
                    bank_bcra_code="0014",
                    bank_name="Banco Provincia",
                    benefit_type=benefit_type,
                    percent_off=percent_off,
                    installments_count=installments_count,
                    cap_amount_ars=cap_amount_ars,
                    cap_period=cap_period,
                    min_purchase_ars=parse_min_purchase_ars(f"{bajada} {legal}"),
                    unified_cap_group=unified_group,
                    channel="instore",
                    valid_days_mask=valid_days_mask,
                    valid_from=valid_from,
                    valid_until=valid_until,
                    excluded_categories=parse_excluded_categories(legal),
                    is_stackable=parse_is_stackable(f"{bajada} {legal}"),
                    eligibility_note=parse_eligibility_note(combined),
                    conditions=clean_text(
                        f"{title}. {bajada}. {legal}".strip(". "),
                        4000,
                    ),
                )
            )
        return deals
