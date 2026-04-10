from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RawFetchRecord:
    """One captured HTTP response or API payload for downstream bronze storage."""

    source: str
    url: str
    http_status: int | None
    content_type: str | None
    body_text: str | None
    body_bytes_b64: str | None = None
    fetched_at: str = field(default_factory=_utc_now_iso)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
