import json
import re
from datetime import UTC, date, datetime
from typing import Any

from santoahorro_scrapers.base.client import BROWSER_LIKE_UA, HttpClient
from santoahorro_scrapers.base.models import (
    ALL_DAYS_MASK,
    BenefitType,
    PaymentMethodId,
    PromoChannel,
    RawPayload,
    ScrapedDiscount,
    Weekday,
    weekdays_to_mask,
)
from santoahorro_scrapers.base.parsing import (
    is_non_amba_only_promo,
    normalize_bank_key,
    normalize_key,
    parse_cap_ars,
    parse_card_scope,
    parse_eligibility_note,
    parse_excluded_categories,
    parse_is_stackable,
    today_argentina,
    truncate_text,
)
from santoahorro_scrapers.base.scraper import BaseScraper

DIA_PROMOS_URL = "https://diaonline.supermercadosdia.com.ar/medios-de-pago-y-promociones"

_DAY_KEY_MAP: dict[str, Weekday] = {
    "monday": "mon",
    "tuesday": "tue",
    "wednesday": "wed",
    "thursday": "thu",
    "friday": "fri",
    "saturday": "sat",
    "sunday": "sun",
}


def _extract_cards_json(html: str) -> list[dict[str, Any]]:
    decoder = json.JSONDecoder()
    for match in re.finditer(r'"cards"\s*:\s*\[', html):
        arr_start = match.end() - 1
        try:
            obj, _ = decoder.raw_decode(html, arr_start)
        except json.JSONDecodeError:
            continue
        if (
            isinstance(obj, list)
            and obj
            and isinstance(obj[0], dict)
            and ("daysToShow" in obj[0] or "terms" in obj[0])
        ):
            return [x for x in obj if isinstance(x, dict)]
    return []


def _parse_validity_end(terms: str) -> date | None:
    m = re.search(r"hasta\s+el\s+(\d{1,2})/(\d{1,2})/(\d{2,4})", terms, re.I)
    if not m:
        return None
    day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if year < 100:
        year += 2000
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _detect_payment_method(bank_label: str, norm_text: str) -> PaymentMethodId:
    combined = f"{normalize_key(bank_label)} {norm_text}"
    if "modo" in combined:
        return "modo"
    if "mercado pago" in combined or "mercadopago" in combined:
        return "mercado_pago"
    if "cuenta dni" in combined:
        return "cuenta_dni"
    if "debito" in combined and "credito" not in combined:
        return "debito"
    if "credito" in combined:
        return "credito"
    if "debito" in combined:
        return "debito"
    return "credito"


class DiaPromosScraper(BaseScraper):
    source_key = "dia_promos"

    def fetch(self, client: HttpClient) -> RawPayload:
        html = client.get_text(DIA_PROMOS_URL, headers={"User-Agent": BROWSER_LIKE_UA})
        cards = _extract_cards_json(html)
        return RawPayload(
            source_key=self.source_key,
            fetched_at=datetime.now(tz=UTC),
            payload=cards,
        )

    def parse(self, raw: RawPayload) -> list[ScrapedDiscount]:
        cards = (
            _extract_cards_json(raw.payload)
            if isinstance(raw.payload, str)
            else (raw.payload if isinstance(raw.payload, list) else [])
        )
        today = today_argentina()
        deals: list[ScrapedDiscount] = []
        seen_refs: set[str] = set()

        for idx, card in enumerate(cards):
            if not isinstance(card, dict) or not card.get("active", True):
                continue

            title = str(card.get("__editorItemTitle") or "").strip()
            terms = str(card.get("terms") or "").strip()
            combined = f"{title} {terms}"
            norm = normalize_key(combined)

            if is_non_amba_only_promo(combined):
                continue

            valid_until = _parse_validity_end(terms)
            if valid_until and valid_until < today:
                continue

            pct_match = re.search(r"(\d{1,3})\s*%", combined)
            inst_match = re.search(r"(\d{1,2})\s*cuotas?\s+sin\s+inter[eé]s", combined, re.I)

            benefit_type: BenefitType = "cashback"
            percent_off: int | None = None
            installments_count: int | None = None
            if pct_match:
                percent_off = int(pct_match.group(1))
                if not (1 <= percent_off <= 100):
                    continue
                benefit_type = "cashback" if "reintegro" in norm else "instant_discount"
            elif inst_match:
                installments_count = int(inst_match.group(1))
                if not (1 <= installments_count <= 36):
                    continue
                benefit_type = "installments"
            else:
                continue

            days_obj = card.get("daysToShow") or {}
            mapped_days = [
                wk
                for key, wk in _DAY_KEY_MAP.items()
                if isinstance(days_obj, dict) and days_obj.get(key)
            ]
            valid_days_mask = weekdays_to_mask(mapped_days) if mapped_days else ALL_DAYS_MASK

            avail = card.get("availableOn") or {}
            has_online = bool(avail.get("online")) if isinstance(avail, dict) else False
            has_store = bool(avail.get("store")) if isinstance(avail, dict) else True
            if has_online and has_store:
                channel: PromoChannel = "both"
            elif has_online:
                channel = "online"
            else:
                channel = "instore"

            assoc_banks = card.get("associatedBanks") or []
            bank_names = [
                str(b.get("__editorItemTitle") or "").strip()
                for b in assoc_banks
                if isinstance(b, dict)
            ]
            bank_names = [n for n in bank_names if n]
            target_banks = bank_names if bank_names else [title]

            cap_amount_ars, cap_period = parse_cap_ars(terms)
            excluded = parse_excluded_categories(terms)
            is_stackable = parse_is_stackable(terms)
            card_scope = parse_card_scope(terms)
            eligibility_note = parse_eligibility_note(combined)

            for b_name in target_banks:
                bank_id = normalize_bank_key(f"{b_name} {title}")
                pm_id = _detect_payment_method(b_name, norm)
                slug = normalize_key(title or b_name)[:48].replace(" ", "-")
                bank_key = bank_id or "general"
                ext_ref = truncate_text(f"dia:{idx}:{slug}:{bank_key}", 160)
                if ext_ref in seen_refs:
                    continue
                seen_refs.add(ext_ref)
                deals.append(
                    ScrapedDiscount(
                        external_ref=ext_ref,
                        source="oficial",
                        source_url=DIA_PROMOS_URL,
                        chain_id="dia",
                        payment_method_id=pm_id,
                        bank_issuer_id=bank_id,
                        bank_name=b_name or None,
                        benefit_type=benefit_type,
                        percent_off=percent_off,
                        installments_count=installments_count,
                        cap_amount_ars=cap_amount_ars,
                        cap_period=cap_period,
                        channel=channel,
                        valid_days_mask=valid_days_mask,
                        valid_until=valid_until,
                        excluded_categories=excluded,
                        is_stackable=is_stackable,
                        card_scope=card_scope,
                        eligibility_note=eligibility_note,
                        conditions=truncate_text(title if not terms else f"{title}. {terms}", 280),
                    )
                )
        return deals
