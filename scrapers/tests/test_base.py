import httpx
import pytest
from pydantic import ValidationError

from santoahorro_scrapers.base.client import (
    HttpClient,
    SourceBlockedError,
    validate_outbound_url,
)
from santoahorro_scrapers.base.models import ScrapedDiscount, ScrapedStore, weekdays_to_mask


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.com/promos.xml",
        "http://localhost:8000/api/health",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://192.168.1.10/internal",
        "http://10.0.0.1/secret",
    ],
)
def test_validate_outbound_url_blocks_ssrf_targets(bad_url: str) -> None:
    with pytest.raises(ValueError):
        validate_outbound_url(bad_url)


def test_validate_outbound_url_allows_public_https() -> None:
    url = "https://www.modo.com.ar/promos"
    assert validate_outbound_url(url) == url


def test_http_client_detects_waf_block_without_retry() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            500,
            text="<html><body>Web Page Blocked! Attack ID: 20000051</body></html>",
        )

    transport = httpx.MockTransport(handler)
    with HttpClient(resolve_dns=False, max_retries=2, transport=transport) as client:
        with pytest.raises(SourceBlockedError):
            client.get_text("https://www.coto.com.ar/descuentos")
    assert calls == 1


def test_http_client_retries_on_429_then_succeeds() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, text="Too Many Requests")
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    with HttpClient(resolve_dns=False, max_retries=2, transport=transport) as client:
        assert client.get_json("https://example.com/data") == {"ok": True}
    assert calls == 2


def test_scraped_store_and_discount_validation() -> None:
    store = ScrapedStore(
        external_source="vtex_carrefour",
        external_id="0404PR",
        name="Carrefour Express Medrano",
        chain_id="carrefour",
        store_format="Express",
        store_type="supermercado",
        is_full_basket=True,
        address="Av. Medrano 686",
        barrio="Almagro",
        zona_amba="caba",
        latitude=-34.602,
        longitude=-58.421,
    )
    deal = ScrapedDiscount(
        external_ref="modo:coto-nov26:galicia",
        source_url="https://www.modo.com.ar/promos/coto-nov26",
        chain_id=store.chain_id,
        payment_method_id="modo",
        bank_issuer_id="galicia",
        bank_bcra_code="0007",
        benefit_type="cashback",
        percent_off=25,
        cap_amount_ars=10000,
        cap_period="mensual",
        valid_days_mask=weekdays_to_mask(["tue"]),
        excluded_categories=["carnes"],
        conditions="Solo compras presenciales. Excluye carnes.",
    )
    assert deal.source == "oficial"
    assert deal.percent_off == 25
    assert deal.valid_days_mask == 2

    # Installments requires installments_count
    with pytest.raises(ValidationError):
        ScrapedDiscount(
            external_ref="bad-inst",
            source_url="https://www.modo.com.ar/promos",
            chain_id="coto",
            payment_method_id="credito",
            benefit_type="installments",
            installments_count=None,
        )

    # Non-installments requires percent_off
    with pytest.raises(ValidationError):
        ScrapedDiscount(
            external_ref="bad-pct",
            source_url="https://www.modo.com.ar/promos",
            chain_id="coto",
            payment_method_id="modo",
            benefit_type="cashback",
            percent_off=None,
        )

    # Target required
    with pytest.raises(ValidationError):
        ScrapedDiscount(
            external_ref="no-target",
            source_url="https://www.modo.com.ar/promos",
            payment_method_id="modo",
            percent_off=20,
        )
