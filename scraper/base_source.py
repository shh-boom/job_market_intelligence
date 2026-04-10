from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator

from scraper.http_client import PoliteHttpClient
from scraper.models import RawFetchRecord


class RawSource(ABC):
    """Pluggable source: yields raw records (HTML/JSON as text) for bronze storage."""

    name: str

    def __init__(self, client: PoliteHttpClient) -> None:
        self._client = client

    @abstractmethod
    def iter_records(self) -> Iterator[RawFetchRecord]:
        """Yield one RawFetchRecord per HTTP resource (page or API call)."""
        raise NotImplementedError
