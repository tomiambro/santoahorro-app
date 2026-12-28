from santoahorro_scrapers.base.scraper import BaseScraper
from santoahorro_scrapers.sources.coto import CotoPromosScraper
from santoahorro_scrapers.sources.cuenta_dni import CuentaDniScraper
from santoahorro_scrapers.sources.dia import DiaPromosScraper
from santoahorro_scrapers.sources.farmacity import FarmacityPromosScraper
from santoahorro_scrapers.sources.jumbo import JumboPromosScraper
from santoahorro_scrapers.sources.modo import ModoPromosScraper

SCRAPER_REGISTRY: dict[str, type[BaseScraper]] = {
    ModoPromosScraper.source_key: ModoPromosScraper,
    CuentaDniScraper.source_key: CuentaDniScraper,
    JumboPromosScraper.source_key: JumboPromosScraper,
    DiaPromosScraper.source_key: DiaPromosScraper,
    FarmacityPromosScraper.source_key: FarmacityPromosScraper,
    CotoPromosScraper.source_key: CotoPromosScraper,
}


def list_scraper_keys() -> list[str]:
    return list(SCRAPER_REGISTRY.keys())


def get_scraper(source_key: str) -> BaseScraper:
    cls = SCRAPER_REGISTRY.get(source_key)
    if cls is None:
        valid = ", ".join(list_scraper_keys())
        raise KeyError(f"Unknown scraper {source_key!r}. Valid keys: {valid}")
    return cls()
