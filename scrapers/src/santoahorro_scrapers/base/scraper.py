from abc import ABC, abstractmethod

from santoahorro_scrapers.base.client import HttpClient
from santoahorro_scrapers.base.models import RawPayload, ScrapedDiscount, ScrapedStore


class BaseScraper(ABC):
    source_key: str
    uses_browser: bool = False

    @abstractmethod
    def fetch(self, client: HttpClient) -> RawPayload:
        """Fetch raw payload from the upstream Oficial source."""

    @abstractmethod
    def parse(self, raw: RawPayload) -> list[ScrapedDiscount]:
        """Parse a RawPayload into validated ScrapedDiscount items."""

    def run(self, client: HttpClient | None = None) -> list[ScrapedDiscount]:
        if client is not None:
            return self.parse(self.fetch(client))
        with HttpClient() as owned_client:
            return self.parse(self.fetch(owned_client))


class BaseStoreSeeder(ABC):
    source_key: str

    @abstractmethod
    def fetch(self, client: HttpClient) -> RawPayload:
        """Fetch raw store location payload from upstream source."""

    @abstractmethod
    def parse(self, raw: RawPayload) -> list[ScrapedStore]:
        """Parse raw store location payload into validated AMBA ScrapedStore items."""

    def run(self, client: HttpClient | None = None) -> list[ScrapedStore]:
        if client is not None:
            return self.parse(self.fetch(client))
        with HttpClient() as owned_client:
            return self.parse(self.fetch(owned_client))
