"""Opaque thread ids — prefer Phase 9 UUID helpers when installed."""

from __future__ import annotations

import re
import uuid

try:
    from amc_nl_privacy.threads import is_valid_thread_id, new_thread_id

    create_thread_id = new_thread_id
    validate_thread_id = is_valid_thread_id
except ImportError:

    _UUID4 = re.compile(
        r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
        re.I,
    )

    def create_thread_id() -> str:
        return str(uuid.uuid4())

    def validate_thread_id(s: str) -> bool:
        return bool(s and _UUID4.match(s.strip()))
