from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlencode

from scraper.base_source import RawSource
from scraper.http_client import PoliteHttpClient
from scraper.models import RawFetchRecord

# Public job-board API (no key). Terms: https://www.arbeitnow.com/blog/job-board-api
ARBEITNOW_API_BASE = "https://www.arbeitnow.com/api/job-board-api"

# Same-origin request fingerprint (many sites expect this). Cloudflare may still block datacenter IPs.
ARBEITNOW_REQUEST_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.arbeitnow.com/",
    "Origin": "https://www.arbeitnow.com",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
}


class ArbeitnowJobBoardSource(RawSource):
    """
    Fetches pages from Arbeitnow's public Job Board API and yields one bronze row per job.

    Each row's body_text is the JSON string for a single job object from the API ``data`` array.
    Respect API terms: do not abuse (reasonable page count, throttle via PoliteHttpClient), link back when publishing.
    """

    name = "arbeitnow_api"

    def __init__(
        self,
        client: PoliteHttpClient,
        *,
        pages: int = 1,
        start_page: int = 1,
        visa_sponsorship: bool | None = None,
        snapshot_path: Path | str | None = None,
    ) -> None:
        super().__init__(client)
        self._snapshot_path = Path(snapshot_path) if snapshot_path else None
        if pages < 1:
            raise ValueError("pages must be >= 1")
        if start_page < 1:
            raise ValueError("start_page must be >= 1")
        self._pages = pages
        self._start_page = start_page
        self._visa_sponsorship = visa_sponsorship

    def _page_url(self, page: int) -> str:
        params: dict[str, Any] = {"page": page}
        if self._visa_sponsorship is True:
            params["visa_sponsorship"] = "true"
        elif self._visa_sponsorship is False:
            params["visa_sponsorship"] = "false"
        q = urlencode(params)
        return f"{ARBEITNOW_API_BASE}?{q}"

    def _yield_jobs_from_payload(self, payload: dict[str, Any], *, page: int, url: str, http_status: int) -> Iterator[RawFetchRecord]:
        jobs = payload.get("data")
        if not isinstance(jobs, list):
            yield RawFetchRecord(
                source=self.name,
                url=url,
                http_status=http_status,
                content_type="application/json",
                body_text=json.dumps(payload, ensure_ascii=False)[:10000],
                extra={"page": page, "error": "unexpected_shape"},
            )
            return
        for job in jobs:
            if not isinstance(job, dict):
                continue
            job_url = job.get("url") or url
            slug = job.get("slug")
            body = json.dumps(job, ensure_ascii=False)
            yield RawFetchRecord(
                source=self.name,
                url=str(job_url),
                http_status=http_status,
                content_type="application/json",
                body_text=body,
                extra={"page": page, "slug": slug},
            )

    def _iter_from_snapshot(self) -> Iterator[RawFetchRecord]:
        assert self._snapshot_path is not None
        path = self._snapshot_path
        if not path.is_file():
            yield RawFetchRecord(
                source=self.name,
                url=f"file://{path.resolve()}",
                http_status=None,
                content_type=None,
                body_text=None,
                extra={"error": "snapshot_not_found", "path": str(path)},
            )
            return
        raw_text = path.read_text(encoding="utf-8")
        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as e:
            yield RawFetchRecord(
                source=self.name,
                url=f"file://{path.resolve()}",
                http_status=None,
                content_type=None,
                body_text=raw_text[:2000],
                extra={"error": "invalid_json_snapshot", "detail": str(e)},
            )
            return
        if not isinstance(payload, dict):
            yield RawFetchRecord(
                source=self.name,
                url=f"file://{path.resolve()}",
                http_status=None,
                content_type=None,
                body_text=None,
                extra={"error": "snapshot_not_object"},
            )
            return
        yield from self._yield_jobs_from_payload(
            payload,
            page=self._start_page,
            url=f"file://{path.resolve()}",
            http_status=200,
        )

    def iter_records(self) -> Iterator[RawFetchRecord]:
        if self._snapshot_path is not None:
            yield from self._iter_from_snapshot()
            return

        for page in range(self._start_page, self._start_page + self._pages):
            url = self._page_url(page)
            resp = self._client.get(url, headers=ARBEITNOW_REQUEST_HEADERS)
            if resp.status_code != 200:
                snippet = resp.text[:5000] if resp.text else None
                extra: dict[str, Any] = {"page": page, "error": "non_200"}
                if snippet and ("Just a moment" in snippet or "cf-chl" in snippet or "__cf_chl" in snippet):
                    extra["cloudflare_challenge"] = True
                    extra["hint"] = (
                        "Cloudflare blocked this request. Try: (1) run from home network, "
                        "(2) save API JSON from the browser and use --arbeitnow-from-json PATH — see docs/ARBEITNOW.md"
                    )
                yield RawFetchRecord(
                    source=self.name,
                    url=url,
                    http_status=resp.status_code,
                    content_type=resp.headers.get("content-type"),
                    body_text=snippet,
                    extra=extra,
                )
                return
            try:
                payload = resp.json()
            except json.JSONDecodeError:
                yield RawFetchRecord(
                    source=self.name,
                    url=url,
                    http_status=resp.status_code,
                    content_type=resp.headers.get("content-type"),
                    body_text=resp.text[:5000] if resp.text else None,
                    extra={"page": page, "error": "invalid_json"},
                )
                return

            if not isinstance(payload, dict):
                yield RawFetchRecord(
                    source=self.name,
                    url=url,
                    http_status=resp.status_code,
                    content_type=resp.headers.get("content-type"),
                    body_text=resp.text[:5000] if resp.text else None,
                    extra={"page": page, "error": "unexpected_shape"},
                )
                return

            yield from self._yield_jobs_from_payload(payload, page=page, url=url, http_status=resp.status_code)
