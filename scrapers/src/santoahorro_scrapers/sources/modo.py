import re
from datetime import UTC, date, datetime
from typing import Any

from bs4 import BeautifulSoup
from lxml import etree

from santoahorro_scrapers.base.client import HttpClient
from santoahorro_scrapers.base.models import (
    ALL_DAYS_MASK,
    BenefitType,
    PromoChannel,
    RawPayload,
    ScrapedDiscount,
    Weekday,
    weekdays_to_mask,
)
from santoahorro_scrapers.base.parsing import (
    clean_text,
    is_non_amba_only_promo,
    normalize_bank_key,
    normalize_chain_id,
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

MODO_LLMS_URL = "https://www.modo.com.ar/promos/llms.txt"
MODO_SITEMAP_URL = "https://www.modo.com.ar/promos/sitemap.xml"
MODO_BENEFIT_API = "https://www.modo.com.ar/promos/api/rewards/v2/benefit"

_DAY_MAP: dict[str, Weekday] = {
    "monday": "mon",
    "tuesday": "tue",
    "wednesday": "wed",
    "thursday": "thu",
    "friday": "fri",
    "saturday": "sat",
    "sunday": "sun",
}

_TARGET_SLUG_KEYWORDS = (
    "coto",
    "jumbo",
    "disco",
    "superdia",
    "dia-",
    "-dia",
    "carrefour",
    "changomas",
    "makro",
    "farmacity",
    "vea",
    "supermercado",
    "farmacia",
)


def _extract_slugs_from_llms(text: str) -> list[str]:
    slugs = re.findall(r"https://www\.modo\.com\.ar/promos/([a-z0-9\-]+)", text, re.I)
    seen: set[str] = set()
    result: list[str] = []
    for slug in slugs:
        lower = slug.lower()
        if lower in seen:
            continue
        if any(k in lower for k in _TARGET_SLUG_KEYWORDS):
            seen.add(lower)
            result.append(slug)
    return result


def _extract_slugs_from_sitemap(xml_text: str, *, max_slugs: int = 40) -> list[str]:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=True)
    root = etree.fromstring(xml_text.encode("utf-8"), parser=parser)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    result: list[str] = []
    seen: set[str] = set()
    for loc in root.xpath("//sm:loc/text()", namespaces=ns):
        m = re.search(r"https://www\.modo\.com\.ar/promos/([a-z0-9\-]+)$", loc.strip(), re.I)
        if not m:
            continue
        slug = m.group(1)
        lower = slug.lower()
        if lower in seen:
            continue
        if any(k in lower for k in _TARGET_SLUG_KEYWORDS):
            seen.add(lower)
            result.append(slug)
            if len(result) >= max_slugs:
                break
    return result


def _parse_iso_date(val: Any) -> date | None:
    if not val:
        return None
    s = str(val).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _html_to_text(raw_html: str) -> str:
    if not raw_html:
        return ""
    return BeautifulSoup(raw_html, "lxml").get_text(" ", strip=True)


class ModoPromosScraper(BaseScraper):
    source_key = "modo_promos"

    def __init__(self, *, include_sitemap: bool = False, max_slugs: int = 40) -> None:
        self.include_sitemap = include_sitemap
        self.max_slugs = max_slugs

    def fetch(self, client: HttpClient) -> RawPayload:
        llms_text = client.get_text(MODO_LLMS_URL)
        slugs = _extract_slugs_from_llms(llms_text)

        if self.include_sitemap and len(slugs) < self.max_slugs:
            sitemap_xml = client.get_text(MODO_SITEMAP_URL, timeout=30.0)
            for slug in _extract_slugs_from_sitemap(sitemap_xml, max_slugs=self.max_slugs):
                if slug not in slugs:
                    slugs.append(slug)
                if len(slugs) >= self.max_slugs:
                    break

        entries: list[dict[str, Any]] = []
        for slug in slugs[: self.max_slugs]:
            benefit = client.get_json(f"{MODO_BENEFIT_API}/{slug}")
            if not isinstance(benefit, dict):
                continue

            banks: list[dict[str, Any]] = []
            page = 1
            total_pages = 1
            while page <= total_pages and page <= 5:
                bank_payload = client.get_json(
                    f"{MODO_BENEFIT_API}/{slug}/banks",
                    params={"page": page} if page > 1 else None,
                )
                if isinstance(bank_payload, dict):
                    page_banks = bank_payload.get("banks") or []
                    if isinstance(page_banks, list):
                        banks.extend(b for b in page_banks if isinstance(b, dict))
                    pag = bank_payload.get("pagination") or {}
                    total_pages = int(pag.get("total_pages") or 1)
                else:
                    break
                page += 1

            entries.append({"slug": slug, "benefit": benefit, "banks": banks})

        return RawPayload(
            source_key=self.source_key,
            fetched_at=datetime.now(tz=UTC),
            payload=entries,
            metadata={"slugs_fetched": len(entries)},
        )

    def parse(self, raw: RawPayload) -> list[ScrapedDiscount]:
        entries = raw.payload if isinstance(raw.payload, list) else []
        today = today_argentina()
        deals: list[ScrapedDiscount] = []

        for entry in entries:
            if not isinstance(entry, dict):
                continue
            slug = str(entry.get("slug") or "").strip()
            benefit = entry.get("benefit") or {}
            banks = entry.get("banks") or []
            if not slug or not isinstance(benefit, dict):
                continue

            if str(benefit.get("status") or "").lower() != "active":
                continue

            name = str(benefit.get("name") or "")
            card = benefit.get("card") or {}
            validity_place = str(card.get("validity_place") or "")
            search_tags = str(benefit.get("search_tags") or "")
            terms_text = _html_to_text(str(benefit.get("terms_and_conditions") or ""))
            details = benefit.get("details") or {}
            faq_text = _html_to_text(str(details.get("faq") or ""))
            combined_text = f"{name} {validity_place} {search_tags} {terms_text}"

            participating_bank = str(card.get("participating_bank") or "")
            if is_non_amba_only_promo(f"{name} {validity_place} {participating_bank} {slug}"):
                continue

            chain_id, _ = normalize_chain_id(validity_place) if validity_place else (None, "")
            if chain_id is None:
                chain_id, _ = normalize_chain_id(slug)
            if chain_id is None:
                chain_id, _ = normalize_chain_id(name)
            store_type_filter = None
            if chain_id is None:
                vp_norm = validity_place.strip().lower()
                if vp_norm in {"farmacia", "farmacias"}:
                    store_type_filter = ["farmacia"]
                elif vp_norm in {"supermercado", "supermercados"}:
                    store_type_filter = ["supermercado"]
                else:
                    # Skip unrecognized specific merchants and non-grocery promos.
                    continue

            conditions_obj = benefit.get("conditions") or {}
            schedule = conditions_obj.get("schedule") or {}
            valid_from = _parse_iso_date(schedule.get("start_date")) or _parse_iso_date(
                benefit.get("display_start_date")
            )
            valid_until = _parse_iso_date(schedule.get("stop_date")) or _parse_iso_date(
                benefit.get("display_stop_date")
            )
            if valid_until and valid_until < today:
                continue
            if valid_from and valid_until and valid_until < valid_from:
                valid_from = None

            raw_days = schedule.get("days_of_week") or []
            mapped_days = [_DAY_MAP[d.lower()] for d in raw_days if str(d).lower() in _DAY_MAP]
            valid_days_mask = weekdays_to_mask(mapped_days) if mapped_days else ALL_DAYS_MASK

            flows = (conditions_obj.get("payment_flow") or {}).get("flows") or []
            flow_set = {str(f).lower() for f in flows}
            channel: PromoChannel = "instore"
            if "instore" in flow_set and "online" in flow_set:
                channel = "both"
            elif "online" in flow_set:
                channel = "online"

            b_type_raw = str(benefit.get("type") or "").lower()
            benefit_text = f"{card.get('benefit') or ''} {name}"
            pct_match = re.search(r"(\d{1,3})\s*%", benefit_text)
            inst_match = re.search(r"(\d{1,2})\s*cuotas?", benefit_text, re.I)

            benefit_type: BenefitType = "cashback"
            percent_off: int | None = None
            installments_count: int | None = None

            if b_type_raw == "installments" or (not pct_match and inst_match):
                benefit_type = "installments"
                installments_count = int(inst_match.group(1)) if inst_match else None
                if not installments_count:
                    continue
            else:
                if not pct_match:
                    continue
                percent_off = int(pct_match.group(1))
                if not (1 <= percent_off <= 100):
                    continue
                if "descuento" in b_type_raw:
                    benefit_type = "instant_discount"
                else:
                    benefit_type = "cashback"

            cap_raw = str(card.get("cashback_cap") or "").strip()
            cap_amount_ars: int | None = None
            cap_period = None
            if cap_raw == "0":
                cap_period = "sin_tope"
            elif cap_raw.isdigit() and int(cap_raw) > 0:
                cap_amount_ars = int(cap_raw)
                _, parsed_period = parse_cap_ars(terms_text)
                cap_period = parsed_period if parsed_period != "sin_tope" else "mensual"
            else:
                cap_amount_ars, cap_period = parse_cap_ars(terms_text)

            excluded = parse_excluded_categories(terms_text)
            is_stackable = parse_is_stackable(f"{faq_text} {terms_text}")
            min_purchase_ars = parse_min_purchase_ars(f"{card.get('benefit') or ''} {terms_text}")

            card_bits: list[str] = []
            if benefit.get("debit_list"):
                card_bits.append("Débito")
            if benefit.get("credit_list"):
                card_bits.append("Crédito")
            nets = sorted(
                {
                    str(n).replace("_", " ").title()
                    for n in (
                        list(benefit.get("debit_list") or [])
                        + list(benefit.get("credit_list") or [])
                    )
                    if str(n).lower() in ("visa", "master", "cabal", "maestro", "american_express")
                }
            )
            card_scope = parse_card_scope(f"{' '.join(card_bits)} {' '.join(nets)}")
            eligibility_note = parse_eligibility_note(combined_text)
            summary_fallback = f"{card.get('benefit') or name}. {eligibility_note}".strip(". ")
            cond_summary = clean_text(terms_text or summary_fallback, 4000)
            source_url = f"https://www.modo.com.ar/promos/{slug}"

            bank_rows = banks if banks else [{}]
            emitted_refs: set[str] = set()
            for bk in bank_rows:
                b_name = str(bk.get("name") or "").strip() or None
                bcra = str(bk.get("bcra_code") or "").strip() or None
                hub_id = str(bk.get("hub_bank_id") or "").strip() or None
                bank_id = normalize_bank_key(b_name, bcra_code=bcra, modo_hub_id=hub_id)
                if banks and bank_id is None:
                    # Skip unrecognized regional banks rather than emitting bank_issuer_id=None.
                    continue
                bank_key = bank_id or hub_id or bcra or "all"
                ext_ref = truncate_text(f"modo:{slug}:{bank_key}", 160)
                if ext_ref in emitted_refs:
                    continue
                emitted_refs.add(ext_ref)

                deals.append(
                    ScrapedDiscount(
                        external_ref=ext_ref,
                        source="oficial",
                        source_url=source_url,
                        chain_id=chain_id,
                        store_type_filter=store_type_filter,
                        payment_method_id="modo",
                        bank_issuer_id=bank_id,
                        bank_bcra_code=bcra,
                        bank_modo_hub_id=hub_id,
                        bank_name=b_name,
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
                        conditions=cond_summary,
                    )
                )
        return deals
