from __future__ import annotations

import urllib.robotparser
from urllib.parse import urljoin, urlparse


def allowed_by_robots(user_agent: str, url: str, robots_cache: dict[str, urllib.robotparser.RobotFileParser | None]) -> bool:
    """
    Return True if robots.txt allows *user_agent* to fetch *url*, or if robots.txt is missing/unreachable
    (policy: fail open for learning projects — tighten to fail-closed in production if required).
    """
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return False
    base = f"{parsed.scheme}://{parsed.netloc}"
    if base not in robots_cache:
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(urljoin(base, "/robots.txt"))
        try:
            rp.read()
        except Exception:
            robots_cache[base] = None
        else:
            robots_cache[base] = rp
    rp = robots_cache[base]
    if rp is None:
        return True
    return rp.can_fetch(user_agent, url)
