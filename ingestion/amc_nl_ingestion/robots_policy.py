"""Optional robots.txt check — §4.1 awareness; logs only (does not block corpus fetch by default)."""

from __future__ import annotations

import logging
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)


def _path_allowed(path: str, disallow_prefixes: list[str]) -> bool:
    for prefix in disallow_prefixes:
        if prefix and path.startswith(prefix):
            return False
    return True


def fetch_disallow_rules(robots_url: str, client: httpx.Client) -> list[str]:
    """Return Disallow path prefixes for User-agent: * (best-effort)."""
    try:
        r = client.get(robots_url)
        if r.status_code != 200:
            return []
        prefixes: list[str] = []
        agent_star = False
        for line in r.text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            low = line.lower()
            if low.startswith("user-agent:"):
                ua = line.split(":", 1)[1].strip()
                agent_star = ua == "*"
                continue
            if agent_star and low.startswith("disallow:"):
                p = line.split(":", 1)[1].strip()
                if p:
                    prefixes.append(p)
        return prefixes
    except Exception as e:  # noqa: BLE001
        logger.debug("robots.txt fetch failed: %s", e)
        return []


def warn_if_disallowed(url: str, client: httpx.Client | None = None) -> str | None:
    """
    If URL path matches a Disallow rule for *, log and return warning message.
    Returns None if allowed or robots unavailable.
    """
    parsed = urlparse(url)
    if not parsed.scheme.startswith("http"):
        return None
    base = f"{parsed.scheme}://{parsed.netloc}"
    robots_url = f"{base}/robots.txt"
    path = parsed.path or "/"

    close = False
    if client is None:
        client = httpx.Client(timeout=DEFAULT_TIMEOUT)
        close = True
    try:
        rules = fetch_disallow_rules(robots_url, client)
        if not rules:
            return None
        if not _path_allowed(path, rules):
            msg = f"robots.txt may disallow {path!r} on {parsed.netloc} — review compliance before production."
            logger.warning(msg)
            return msg
    finally:
        if close:
            client.close()
    return None
