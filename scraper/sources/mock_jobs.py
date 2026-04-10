from __future__ import annotations

import json
import random
from typing import Iterator

from scraper.base_source import RawSource
from scraper.http_client import PoliteHttpClient
from scraper.models import RawFetchRecord


class MockMessyJobsSource(RawSource):
    """
    Generates messy, inconsistent JSON payloads without network calls.
    Use for Kafka/Spark/dbt wiring before you attach a real HTML source.
    """

    name = "mock_messy_jobs"

    def __init__(self, client: PoliteHttpClient, *, count: int = 5, seed: int | None = None) -> None:
        super().__init__(client)
        self._count = count
        self._rng = random.Random(seed)

    def iter_records(self) -> Iterator[RawFetchRecord]:
        titles = ["Sr. Software Engineer", "Software Engineer", "SWE II", "Backend Developer (m/f/d)"]
        locs = ["Berlin, DE", "Berlin", "Remote - EU", "München"]
        for i in range(self._count):
            salary_messy = self._rng.choice(
                [
                    {"min": 70000, "max": 90000, "currency": "EUR"},
                    "70k-90k EUR",
                    None,
                    {"text": "competitive"},
                ]
            )
            payload = {
                "id": f"mock-{i}",
                "title": self._rng.choice(titles),
                "location": self._rng.choice(locs),
                "description": "We use Python, Kafka, and AWS. 3+ years exp.",
                "salary": salary_messy,
                "skills": "Python, SQL,  spark",
                "posted_at": "2026-04-01" if i % 2 == 0 else "01/04/2026",
            }
            body = json.dumps(payload, ensure_ascii=False)
            yield RawFetchRecord(
                source=self.name,
                url=f"https://example.invalid/jobs/{payload['id']}",
                http_status=200,
                content_type="application/json",
                body_text=body,
                extra={"batch_index": i},
            )
