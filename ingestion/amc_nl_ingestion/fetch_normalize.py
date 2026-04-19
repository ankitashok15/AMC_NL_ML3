"""§4.1 Fetch and normalize — HTTP GET to corpus URLs only, HTML → blocks + text, content hash."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from amc_nl_ingestion.blocks import ContentBlock
from amc_nl_ingestion.markdown_normalize import load_markdown_path
from amc_nl_ingestion.normalize_html import html_to_normalized_pipeline
from amc_nl_ingestion.robots_policy import warn_if_disallowed

# Polite UA; do not impersonate a browser fingerprint beyond identifying the job.
DEFAULT_HEADERS = {
    "User-Agent": (
        "AMC-NL-MILE3-corpus-ingestion/0.1 (+https://github.com/; educational RAG corpus; "
        "contact per site policy)"
    ),
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

DEFAULT_TIMEOUT = httpx.Timeout(30.0, connect=10.0)
REQUEST_INTERVAL_SEC = 1.0  # polite spacing between Groww requests


@dataclass
class FetchResult:
    source_url: str
    status_code: int
    raw_html: str
    normalized_text: str
    content_hash: str  # sha256 hex of normalized utf-8 text (from blocks pipeline)
    fetched_at_iso: str
    blocks: list[ContentBlock] = field(default_factory=list)
    robots_warning: str | None = None
    error: str | None = None


def compute_content_hash(normalized_text: str) -> str:
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()


def fetch_and_normalize(client: httpx.Client, url: str, *, check_robots: bool = True) -> FetchResult:
    from datetime import datetime, timezone

    fetched_at_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    robots_warning: str | None = None
    if check_robots:
        robots_warning = warn_if_disallowed(url, client)

    try:
        resp = client.get(url, follow_redirects=True)
        raw = resp.text
        blocks, norm = html_to_normalized_pipeline(raw) if raw else ([], "")
        chash = compute_content_hash(norm)
        err = None if resp.status_code == 200 else f"HTTP {resp.status_code}"
        return FetchResult(
            source_url=url,
            status_code=resp.status_code,
            raw_html=raw,
            normalized_text=norm,
            content_hash=chash,
            fetched_at_iso=fetched_at_iso,
            blocks=blocks,
            robots_warning=robots_warning,
            error=err,
        )
    except Exception as e:  # noqa: BLE001 — surface for logging; no user PII
        return FetchResult(
            source_url=url,
            status_code=0,
            raw_html="",
            normalized_text="",
            content_hash=hashlib.sha256(b"").hexdigest(),
            fetched_at_iso=fetched_at_iso,
            blocks=[],
            robots_warning=robots_warning,
            error=str(e),
        )


def load_from_markdown_snapshot(source_url: str, md_path: Path) -> FetchResult:
    """§4.1 offline path: pre-saved markdown equivalent to page text (dev / air-gapped)."""
    from datetime import datetime, timezone

    fetched_at_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        blocks, norm = load_markdown_path(md_path)
        chash = compute_content_hash(norm)
        raw_placeholder = f"<!-- offline markdown snapshot: {md_path.name} -->\n"
        return FetchResult(
            source_url=source_url,
            status_code=200,
            raw_html=raw_placeholder,
            normalized_text=norm,
            content_hash=chash,
            fetched_at_iso=fetched_at_iso,
            blocks=blocks,
            robots_warning=None,
            error=None if norm else "empty markdown",
        )
    except Exception as e:  # noqa: BLE001
        return FetchResult(
            source_url=source_url,
            status_code=0,
            raw_html="",
            normalized_text="",
            content_hash=hashlib.sha256(b"").hexdigest(),
            fetched_at_iso=fetched_at_iso,
            blocks=[],
            robots_warning=None,
            error=str(e),
        )


def sleep_between_requests() -> None:
    time.sleep(REQUEST_INTERVAL_SEC)
