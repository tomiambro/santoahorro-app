import re
from datetime import UTC, datetime

from bs4 import BeautifulSoup

from santoahorro_scrapers.base.browser import fetch_rendered_html
from santoahorro_scrapers.base.client import HttpClient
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

COTO_PROMOS_URL = "https://www.coto.com.ar/descuentos"


def _detect_payment_method(norm_text: str) -> PaymentMethodId:
    if "modo" in norm_text:
        return "modo"
    if "mercado pago" in norm_text or "mercadopago" in norm_text:
        return "mercado_pago"
    if "cuenta dni" in norm_text:
        return "cuenta_dni"
    if "debito" in norm_text and "credito" not in norm_text:
        return "debito"
    if "credito" in norm_text:
        return "credito"
    if "debito" in norm_text:
        return "debito"
    return "credito"


class CotoPromosScraper(BaseScraper):
    """Tier 2 optional Playwright scraper for Coto's Angular SPA (/descuentos).

    Requires USE_BROWSER=true on the scrapers_browser queue. Never bypasses FortiWeb/WAF blocks.
    """

    source_key = "coto_promos"
    uses_browser = True

    def fetch(self, client: HttpClient) -> RawPayload:
        html = fetch_rendered_html(COTO_PROMOS_URL, wait_ms=4500, timeout_ms=25000)
        return RawPayload(
            source_key=self.source_key,
            fetched_at=datetime.now(tz=UTC),
            payload=html,
        )

    def parse(self, raw: RawPayload) -> list[ScrapedDiscount]:
        html = str(raw.payload or "")
        soup = BeautifulSoup(html, "lxml")

        cards = soup.select("article, .card, .promo-card, .descuento-card, .item-descuento")
        if not cards:
            cards = [
                el
                for el in soup.find_all("div")
                if len(el.get_text(" ", strip=True)) < 500
                and "%" in el.get_text(" ", strip=True)
                and not el.find("div", string=re.compile(r"%"))
            ]

        deals: list[ScrapedDiscount] = []
        seen_refs: set[str] = set()
        for idx, card in enumerate(cards):
            text = card.get_text(" ", strip=True)
            norm = normalize_key(text)
            if not text or is_non_amba_only_promo(text):
                continue

            pct_match = re.search(r"(\d{1,3})\s*%", text)
            inst_match = re.search(r"(\d{1,2})\s*cuotas?\s+sin\s+inter[eé]s", text, re.I)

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

            img_hints = " ".join(
                f"{img.get('alt', '')} {img.get('src', '')}" for img in card.find_all("img")
            )
            bank_id = normalize_bank_key(f"{img_hints} {text}")
            pm_id = _detect_payment_method(norm)
            valid_days_mask = parse_spanish_weekdays(text) or ALL_DAYS_MASK

            has_online = "online" in norm
            has_store = "sucursal" in norm or "presencial" in norm
            if has_online and has_store:
                channel: PromoChannel = "both"
            elif has_online:
                channel = "online"
            else:
                channel = "instore"

            cap_amount_ars, cap_period = parse_cap_ars(text)
            ext_ref = truncate_text(
                f"coto:{idx}:{bank_id or 'general'}:{pm_id}:{percent_off or installments_count}",
                160,
            )
            if ext_ref in seen_refs:
                continue
            seen_refs.add(ext_ref)

            deals.append(
                ScrapedDiscount(
                    external_ref=ext_ref,
                    source="oficial",
                    source_url=COTO_PROMOS_URL,
                    chain_id="coto",
                    payment_method_id=pm_id,
                    bank_issuer_id=bank_id,
                    benefit_type=benefit_type,
                    percent_off=percent_off,
                    installments_count=installments_count,
                    cap_amount_ars=cap_amount_ars,
                    cap_period=cap_period,
                    channel=channel,
                    valid_days_mask=valid_days_mask,
                    excluded_categories=parse_excluded_categories(text),
                    is_stackable=parse_is_stackable(text),
                    card_scope=parse_card_scope(text),
                    eligibility_note=parse_eligibility_note(text),
                    conditions=truncate_text(text, 280),
                )
            )
        return deals
