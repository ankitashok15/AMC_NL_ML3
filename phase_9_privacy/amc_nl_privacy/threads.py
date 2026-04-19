"""Anonymous thread identifiers — §9 minimal collection."""

from __future__ import annotations

import re
import uuid

_UUID_V4 = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.I,
)


def new_thread_id() -> str:
    return str(uuid.uuid4())


def is_valid_thread_id(s: str) -> bool:
    """Opaque UUID string (v4) — no PII."""
    return bool(s and _UUID_V4.match(s.strip()))
