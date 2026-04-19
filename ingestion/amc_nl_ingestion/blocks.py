"""Structured content blocks — intermediate representation before chunking (chunking-embeddings §2.3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

BlockKind = Literal["heading", "paragraph", "table", "list"]


@dataclass
class ContentBlock:
    kind: BlockKind
    text: str
    heading_level: int | None = None

    def to_json_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"kind": self.kind, "text": self.text}
        if self.heading_level is not None:
            d["heading_level"] = self.heading_level
        return d


def blocks_from_json(data: list[dict[str, Any]]) -> list[ContentBlock]:
    out: list[ContentBlock] = []
    for row in data:
        if not isinstance(row, dict):
            continue
        kind = row.get("kind")
        text = row.get("text")
        if kind not in ("heading", "paragraph", "table", "list") or not isinstance(text, str):
            continue
        hl = row.get("heading_level")
        out.append(
            ContentBlock(
                kind=kind,
                text=text,
                heading_level=int(hl) if isinstance(hl, int) else None,
            )
        )
    return out


def blocks_to_normalized_text(blocks: list[ContentBlock]) -> str:
    """Canonical newline-separated body used for content_hash and normalized.txt."""
    parts = [b.text.strip() for b in blocks if b.text and b.text.strip()]
    blob = "\n\n".join(parts)
    return blob.strip()
