from __future__ import annotations

import time
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter


DEFAULT_HEADERS = {
    "User-Agent": (
        "JobMarketResearchBot/0.1 (+https://example.com/bot; contact@example.com) "
        "Python-httpx"
    ),
    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


class PoliteHttpClient:
    """HTTP client with retries, optional delay between requests, and shared session."""

    def __init__(
        self,
        *,
        timeout_s: float = 30.0,
        min_delay_s: float = 1.0,
        headers: dict[str, str] | None = None,
    ) -> None:
        self._min_delay_s = min_delay_s
        self._last_request_mono: float | None = None
        self._client = httpx.Client(
            timeout=timeout_s,
            headers={**DEFAULT_HEADERS, **(headers or {})},
            follow_redirects=True,
        )

    def close(self) -> None:
        self._client.close()

    def _throttle(self) -> None:
        if self._min_delay_s <= 0:
            return
        now = time.monotonic()
        if self._last_request_mono is not None:
            elapsed = now - self._last_request_mono
            if elapsed < self._min_delay_s:
                time.sleep(self._min_delay_s - elapsed)
        self._last_request_mono = time.monotonic()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=1, max=30),
        reraise=True,
    )
    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        self._throttle()
        return self._client.get(url, **kwargs)
