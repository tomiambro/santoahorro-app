import re
from datetime import UTC, datetime

from bs4 import BeautifulSoup

from santoahorro_scrapers.base.client import BROWSER_LIKE_UA, HttpClient
from santoahorro_scrapers.base.models import (
    ALL_DAYS_MASK,
    BenefitType,
    PaymentMethodId,
    PromoChannel,
    RawPayload,
    ScrapedDiscount,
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
    parse_spanish_weekdays,
    truncate_text,
)
from santoahorro_scrapers.base.scraper import BaseScraper

FARMACITY_PROMOS_URL = "https://www.farmacity.com/farmacity/medios-de-pago"

_SECTION_HEADERS = (
    "banco galicia",
    "banco de la nacion argentina",
    "banco comafi",
    "banco icbc",
    "banco macro",
    "banco hipotecario",
    "banco supervielle",
    "banco santander",
    "banco columbia",
    "banco de cordoba",
    "banco provincia",
    "banco patagonia",
    "banco coinag",
    "brubank",
    "tarjeta naranja",
    "mercado pago",
    "american express",
)


def _detect_payment_method(section: str, norm_line: str) -> PaymentMethodId:
    combined = f"{section} {norm_line}"
    if "modo" in combined:
        return "modo"
    if "mercado pago" in combined or "mercadopago" in combined:
        return "mercado_pago"
    if "cuenta dni" in combined:
        return "cuenta_dni"
    if "debito" in norm_line and "credito" not in norm_line:
        return "debito"
    if "credito" in norm_line:
        return "credito"
    if "debito" in norm_line:
        return "debito"
    return "credito"


def _detect_channel(norm_line: str) -> PromoChannel:
    has_online = "on line" in norm_line or "online" in norm_line
    has_store = "sucursal" in norm_line or "presencial" in norm_line
    if has_online and has_store:
        return "both"
    if has_online:
        return "online"
    return "instore"


class FarmacityPromosScraper(BaseScraper):
    source_key = "farmacity_promos"

    def fetch(self, client: HttpClient) -> RawPayload:
        html = client.get_text(FARMACITY_PROMOS_URL, headers={"User-Agent": BROWSER_LIKE_UA})
        return RawPayload(
            source_key=self.source_key,
            fetched_at=datetime.now(tz=UTC),
            payload=html,
        )

    def parse(self, raw: RawPayload) -> list[ScrapedDiscount]:
        html = str(raw.payload or "")
        soup = BeautifulSoup(html, "lxml")
        blocks = [
            el
            for el in soup.find_all(["h1", "h2", "h3", "h4", "h5", "p", "li", "div"])
            if not el.find(["h1", "h2", "h3", "h4", "h5", "p", "li", "div"])
        ]
        lines = [re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() for el in blocks]
        lines = [ln for ln in lines if ln]

        deals: list[ScrapedDiscount] = []
        seen_refs: set[str] = set()
        current_section = ""

        for idx, line in enumerate(lines):
            norm = normalize_key(line)
            if len(norm) <= 45 and any(
                norm == hdr or norm.startswith(hdr) for hdr in _SECTION_HEADERS
            ):
                current_section = norm
                continue
            if not current_section:
                continue
            if len(line) < 20 or len(line) > 550:
                continue
            if "condiciones del banco" in norm or "envio gratis" in norm:
                continue
            if is_non_amba_only_promo(f"{current_section} {line}"):
                continue

            pct_match = re.search(r"(\d{1,3})\s*%", line)
            inst_match = re.search(r"(\d{1,2})\s*(?:cuotas?\s+sin\s+inter[eé]s|csi)", line, re.I)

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

            valid_days_mask = parse_spanish_weekdays(line) or ALL_DAYS_MASK
            pm_id = _detect_payment_method(current_section, norm)
            bank_id = normalize_bank_key(f"{current_section} {line}")
            channel = _detect_channel(norm)
            cap_amount_ars, cap_period = parse_cap_ars(line)
            excluded = parse_excluded_categories(line)
            is_stackable = parse_is_stackable(line)
            card_scope = parse_card_scope(line)
            eligibility_note = parse_eligibility_note(line)

            value_part = percent_off if percent_off is not None else f"{installments_count}c"
            ext_ref = truncate_text(
                f"farmacity:{bank_id or current_section.replace(' ', '_')}:{pm_id}:"
                f"{benefit_type}:{value_part}:{valid_days_mask}:{channel}:{idx}",
                160,
            )
            if ext_ref in seen_refs:
                continue
            seen_refs.add(ext_ref)

            deals.append(
                ScrapedDiscount(
                    external_ref=ext_ref,
                    source="oficial",
                    source_url=FARMACITY_PROMOS_URL,
                    chain_id="farmacity",
                    payment_method_id=pm_id,
                    bank_issuer_id=bank_id,
                    bank_name=current_section.title(),
                    benefit_type=benefit_type,
                    percent_off=percent_off,
                    installments_count=installments_count,
                    cap_amount_ars=cap_amount_ars,
                    cap_period=cap_period,
                    channel=channel,
                    valid_days_mask=valid_days_mask,
                    excluded_categories=excluded,
                    is_stackable=is_stackable,
                    card_scope=card_scope,
                    eligibility_note=eligibility_note,
                    conditions=truncate_text(line, 280),
                )
            )
        return deals
