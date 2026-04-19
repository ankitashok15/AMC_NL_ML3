"""§6.1 — query preprocessing for retrieval (embedding path only)."""

from __future__ import annotations

import re

# Expand abbreviations only for dense query embedding — §6.1 (do not invent facts in user copy).
_EXPANSIONS: tuple[tuple[str, str], ...] = (
    (r"\bELSS\b", "Equity Linked Savings Scheme ELSS"),
    (r"\bSIP\b", "Systematic Investment Plan SIP"),
    (r"\bSTP\b", "Systematic Transfer Plan STP"),
    (r"\bSWP\b", "Systematic Withdrawal Plan SWP"),
    (r"\bNAV\b", "Net Asset Value NAV"),
    (r"\bAUM\b", "Assets Under Management AUM"),
)


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def expand_abbreviations_for_embedding(text: str) -> str:
    """§6.1 — enrich query text passed to the embedder (BGE) only."""
    out = text
    for pattern, replacement in _EXPANSIONS:
        out = re.sub(pattern, replacement, out, flags=re.IGNORECASE)
    return out


def preprocess_for_dense_retrieval(user_message: str) -> str:
    """Full preprocessing chain for the retrieval query string."""
    t = normalize_whitespace(user_message)
    return expand_abbreviations_for_embedding(t)
