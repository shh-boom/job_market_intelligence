from __future__ import annotations

import urllib.robotparser
from typing import Iterator
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scraper.base_source import RawSource
from scraper.http_client import DEFAULT_HEADERS, PoliteHttpClient
from scraper.models import RawFetchRecord
from scraper.robots import allowed_by_robots


class HtmlListDetailSource(RawSource):
    """
    Template for a typical job board: one listing page (or paginated), then detail pages.

    Subclass or copy and fill SELECTORS / URL builders for your target site.
    Always verify the site's Terms of Service and robots.txt before use.
    """

    name = "html_list_detail_template"

    LIST_URL = "https://example.com/jobs"
    LIST_ITEM_LINK_SELECTOR = "a.job-card"
    MAX_DETAIL_PAGES = 10

    def __init__(self, client: PoliteHttpClient, *, user_agent: str | None = None) -> None:
        super().__init__(client)
        self._user_agent = user_agent or DEFAULT_HEADERS["User-Agent"]
        self._robots_cache: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def _listing_job_urls(self, list_html: str, list_page_url: str) -> list[str]:
        soup = BeautifulSoup(list_html, "html.parser")
        urls: list[str] = []
        for a in soup.select(self.LIST_ITEM_LINK_SELECTOR):
            href = a.get("href")
            if not href:
                continue
            urls.append(urljoin(list_page_url, href))
        return urls[: self.MAX_DETAIL_PAGES]

    def iter_records(self) -> Iterator[RawFetchRecord]:
        if not allowed_by_robots(self._user_agent, self.LIST_URL, self._robots_cache):
            return
        r = self._client.get(self.LIST_URL)
        yield RawFetchRecord(
            source=self.name,
            url=str(r.url),
            http_status=r.status_code,
            content_type=r.headers.get("content-type"),
            body_text=r.text,
            extra={"phase": "listing"},
        )
        if r.status_code != 200:
            return
        for job_url in self._listing_job_urls(r.text, str(r.url)):
            if not allowed_by_robots(self._user_agent, job_url, self._robots_cache):
                continue
            d = self._client.get(job_url)
            yield RawFetchRecord(
                source=self.name,
                url=str(d.url),
                http_status=d.status_code,
                content_type=d.headers.get("content-type"),
                body_text=d.text,
                extra={"phase": "detail"},
            )
