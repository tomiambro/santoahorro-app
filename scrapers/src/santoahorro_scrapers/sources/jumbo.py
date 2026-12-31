import json
import re
from datetime import UTC, date, datetime
from typing import Any

from santoahorro_scrapers.base.client import BROWSER_LIKE_UA, HttpClient
from santoahorro_scrapers.base.models import (
    ALL_DAYS_MASK,
    BenefitType,
    CapPeriod,
    PromoChannel,
    RawPayload,
    ScrapedDiscount,
    Weekday,
    weekdays_to_mask,
)
from santoahorro_scrapers.base.parsing import (
    ARGENTINA_TZ,
    clean_text,
    detect_payment_method_and_bank,
    is_non_amba_only_promo,
    normalize_key,
    parse_cap_ars,
    parse_card_scope,
    parse_eligibility_note,
    parse_excluded_categories,
    parse_is_stackable,
    parse_min_purchase_ars,
    today_argentina,
    truncate_text,
)
from santoahorro_scrapers.base.scraper import BaseScraper

JUMBO_BANK_DISCOUNT_URL = (
    "https://www.jumbo.com.ar/api/dataentities/JN/documents/bankDiscount"
    "?_fields=value,id&an=jumboargentina"
)
JUMBO_PROMOS_PAGE_URL = "https://www.jumbo.com.ar/descuentos-del-dia"

_CENCOSUD_DAY_MAP: dict[str, Weekday] = {
    "0": "sun",
    "1": "mon",
    "2": "tue",
    "3": "wed",
    "4": "thu",
    "5": "fri",
    "6": "sat",
    "7": "sun",
}

_ELECTRO_ONLY_MARKERS = (
    "en electro",
    "en electros",
    "televisores",
    "aire acondicionado",
    "aires acondicionados",
    "linea blanca",
    "en tv y mas",
)

_COMBO_PCT_INSTALLMENTS_RE = re.compile(r"^y\s+\d+\s+cuotas?")
_MAX_REASONABLE_PERCENT_OFF = 85


def _ts_to_date(val: Any) -> date | None:
    if not val:
        return None
    try:
        ts = int(val)
    except (TypeError, ValueError):
        return None
    if ts <= 0:
        return None
    return datetime.fromtimestamp(ts, tz=UTC).astimezone(ARGENTINA_TZ).date()


def _compose_conditions(info: str, legals: str) -> str:
    cleaned_info = clean_text(info, 4000)
    cleaned_legals = clean_text(legals, 4000)
    if cleaned_info and cleaned_legals:
        if normalize_key(cleaned_legals) in normalize_key(cleaned_info):
            return cleaned_info
        if normalize_key(cleaned_info) in normalize_key(cleaned_legals):
            return cleaned_legals
        return clean_text(f"{cleaned_info} {cleaned_legals}", 4000)
    return cleaned_info or cleaned_legals


class JumboPromosScraper(BaseScraper):
    source_key = "jumbo_promos"

    def fetch(self, client: HttpClient) -> RawPayload:
        headers = {"User-Agent": BROWSER_LIKE_UA, "Accept": "application/json"}
        data = client.get_json(JUMBO_BANK_DISCOUNT_URL, headers=headers)
        return RawPayload(
            source_key=self.source_key,
            fetched_at=datetime.now(tz=UTC),
            payload=data,
        )

    def parse(self, raw: RawPayload) -> list[ScrapedDiscount]:
        container = raw.payload
        if isinstance(container, dict) and isinstance(container.get("value"), str):
            items = json.loads(container["value"])
        elif isinstance(container, list):
            items = container
        else:
            items = []

        today = today_argentina()
        deals: list[ScrapedDiscount] = []
        seen_refs: set[str] = set()

        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            valid_from = _ts_to_date(item.get("dateStart"))
            valid_until = _ts_to_date(item.get("dateEnd"))
            if valid_until and valid_until < today:
                continue
            if valid_from and valid_until and valid_until < valid_from:
                valid_from = None

            info = str(item.get("info") or "").strip()
            legals = str(item.get("legals") or "").strip()
            discount_text = str(item.get("discountText") or "").strip()
            installments_text = str(item.get("installmentsText") or "").strip()
            banks_raw = item.get("banks") or []
            bank_names = [
                str(b.get("name") or "").strip() for b in banks_raw if isinstance(b, dict)
            ]
            banks_label = " / ".join(n for n in bank_names if n)

            dt_norm = normalize_key(discount_text)
            inst_norm = normalize_key(installments_text)
            detail_text = f"{installments_text} {info} {legals}"
            combined = f"{discount_text} {detail_text} {banks_label}"
            norm = normalize_key(combined)

            if is_non_amba_only_promo(f"{banks_label} {info} {legals}"):
                continue
            if any(marker in norm for marker in _ELECTRO_ONLY_MARKERS):
                continue
            if "cuotas con interes" in dt_norm:
                continue

            try:
                raw_val = round(float(item.get("discount") or 0))
            except (TypeError, ValueError):
                continue
            if raw_val < 1:
                continue

            min_purchase_ars = parse_min_purchase_ars(detail_text)
            cap_amount_ars, cap_period = parse_cap_ars(detail_text)

            benefit_type: BenefitType = "instant_discount"
            percent_off: int | None = None
            installments_count: int | None = None

            # Fixed-ARS cashback promos (e.g., discount="100.00", discountText="mil $",
            # installmentsText="de reintegro en compras mensuales mayores a $400.000").
            if "$" in dt_norm or "mil" in dt_norm or "peso" in dt_norm:
                cashback_ars = raw_val * 1000 if "mil" in dt_norm else raw_val
                if not min_purchase_ars or cashback_ars >= min_purchase_ars:
                    continue
                derived_pct = round((cashback_ars / min_purchase_ars) * 100)
                if not (1 <= derived_pct <= _MAX_REASONABLE_PERCENT_OFF):
                    continue
                benefit_type = "cashback"
                percent_off = derived_pct
                cap_amount_ars = cap_amount_ars or cashback_ars
                inferred_period: CapPeriod = "mensual" if "mes" in norm else "por_compra"
                cap_period = cap_period or inferred_period
            elif (
                "%" in dt_norm
                or (raw_val >= 10 and _COMBO_PCT_INSTALLMENTS_RE.match(dt_norm))
                or ("cuota" not in dt_norm and "cuota" not in inst_norm and "csi" not in dt_norm)
            ):
                if not (1 <= raw_val <= _MAX_REASONABLE_PERCENT_OFF):
                    continue
                percent_off = raw_val
                benefit_type = "cashback" if "reintegro" in norm else "instant_discount"
            elif "cuota" in dt_norm or "cuota" in inst_norm or "csi" in dt_norm:
                if raw_val > 36:
                    continue
                benefit_type = "installments"
                installments_count = raw_val
            else:
                continue

            raw_days = item.get("days") or []
            mapped_days = [
                _CENCOSUD_DAY_MAP[str(d)] for d in raw_days if str(d) in _CENCOSUD_DAY_MAP
            ]
            valid_days_mask = weekdays_to_mask(mapped_days) if mapped_days else ALL_DAYS_MASK

            has_online = bool(item.get("checkout")) or any(
                k in norm for k in ("jumbo.com.ar", "online", "web")
            )
            has_instore = any(k in norm for k in ("presencial", "locales", "sucursal"))
            if "exclusivo online" in norm or "venta no presencial" in norm:
                channel: PromoChannel = "online"
            elif has_online and has_instore:
                channel = "both"
            elif has_online and not has_instore:
                channel = "online"
            else:
                channel = "instore"

            excluded = parse_excluded_categories(detail_text)
            is_stackable = parse_is_stackable(detail_text)
            card_scope = parse_card_scope(detail_text)
            eligibility_note = parse_eligibility_note(combined)
            conditions = _compose_conditions(info, legals)

            target_banks = bank_names if bank_names else [""]
            for b_name in target_banks:
                payment_method_id, bank_id = detect_payment_method_and_bank(
                    b_name, f"{discount_text} {installments_text} {info}"
                )
                slug_bank = bank_id or normalize_key(b_name).replace(" ", "-") or "general"
                ext_ref = truncate_text(
                    f"jumbo:{idx}:{benefit_type}:{raw_val}:{slug_bank}:{valid_days_mask}", 160
                )
                if ext_ref in seen_refs:
                    continue
                seen_refs.add(ext_ref)
                deals.append(
                    ScrapedDiscount(
                        external_ref=ext_ref,
                        source="oficial",
                        source_url=JUMBO_PROMOS_PAGE_URL,
                        chain_id="jumbo",
                        payment_method_id=payment_method_id,
                        bank_issuer_id=bank_id,
                        bank_name=b_name or None,
                        benefit_type=benefit_type,
                        percent_off=percent_off,
                        installments_count=installments_count,
                        min_purchase_ars=min_purchase_ars,
                        cap_amount_ars=cap_amount_ars,
                        cap_period=cap_period,
                        channel=channel,
                        valid_days_mask=valid_days_mask,
                        valid_from=valid_from,
                        valid_until=valid_until,
                        excluded_categories=excluded,
                        is_stackable=is_stackable,
                        card_scope=card_scope,
                        eligibility_note=eligibility_note,
                        conditions=conditions,
                    )
                )
        return deals
