from decimal import Decimal

import pytest
from pydantic import ValidationError

from santoahorro_scrapers.base.client import validate_outbound_url
from santoahorro_scrapers.base.models import ScrapedDeal, ScrapedStore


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


def test_scraped_store_and_deal_validation() -> None:
    store = ScrapedStore(
        external_id="carrefour-palermo-01",
        name="Carrefour Express Palermo",
        chain_slug="carrefour-express",
        is_full_basket=True,
        address="Av. Santa Fe 3200, CABA",
        neighborhood="Palermo",
        latitude=-34.5889,
        longitude=-58.4106,
    )
    deal = ScrapedDeal(
        external_id="modo-galicia-carrefour-tue",
        source_url="https://www.modo.com.ar/promos",
        chain_slug=store.chain_slug,
        discount_percent=25,
        payment_method="modo",
        bank_issuer="Galicia",
        reimbursement_cap_ars=Decimal("10000"),
        valid_days=["tue"],
        excluded_categories=["carnes"],
        conditions_text="Solo compras presenciales. Excluye carnes.",
    )
    assert deal.source == "oficial"
    assert deal.discount_percent == 25

    with pytest.raises(ValidationError):
        ScrapedDeal(
            external_id="invalid-pct",
            source_url="https://www.modo.com.ar/promos",
            discount_percent=150,
            payment_method="modo",
            valid_days=["mon"],
        )
