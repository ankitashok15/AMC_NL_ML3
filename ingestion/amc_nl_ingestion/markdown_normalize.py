"""Load offline markdown/plain snapshots (§4.1 dev path) into ContentBlocks."""

from __future__ import annotations

import re
from pathlib import Path

from amc_nl_ingestion.blocks import ContentBlock, blocks_to_normalized_text


def markdown_file_to_blocks(text: str) -> list[ContentBlock]:
    """
    Best-effort markdown → blocks: ATX headings, pipe tables, paragraphs.
    Skips leading 'Source URL:' / 'Title:' lines often present in saved exports.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    blocks: list[ContentBlock] = []
    i = 0
    # Drop common export header
    while i < len(lines) and lines[i].strip().startswith(("Source URL:", "Title:")):
        i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1

    para: list[str] = []
    table_lines: list[str] = []

    def flush_para() -> None:
        nonlocal para
        if para:
            p = " ".join(x.strip() for x in para if x.strip()).strip()
            if len(p) >= 2:
                blocks.append(ContentBlock(kind="paragraph", text=p))
            para = []

    def flush_table() -> None:
        nonlocal table_lines
        if table_lines:
            blocks.append(ContentBlock(kind="table", text="\n".join(table_lines)))
            table_lines = []

    heading_re = re.compile(r"^(#{1,6})\s+(.+)$")

    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped:
            flush_para()
            flush_table()
            i += 1
            continue

        hm = heading_re.match(stripped)
        if hm:
            flush_para()
            flush_table()
            level = len(hm.group(1))
            title = hm.group(2).strip()
            blocks.append(ContentBlock(kind="heading", text=title, heading_level=level))
            i += 1
            continue

        if "|" in stripped and stripped.count("|") >= 2:
            flush_para()
            table_lines.append(stripped)
            i += 1
            continue

        if table_lines:
            if "|" in stripped:
                table_lines.append(stripped)
                i += 1
                continue
            flush_table()

        para.append(stripped)
        i += 1

    flush_para()
    flush_table()

    return blocks


def load_markdown_path(path: Path) -> tuple[list[ContentBlock], str]:
    text = path.read_text(encoding="utf-8")
    blocks = markdown_file_to_blocks(text)
    if not blocks:
        blob = "\n".join(ln.strip() for ln in text.splitlines() if ln.strip())
        if blob:
            blocks = [ContentBlock(kind="paragraph", text=blob)]
    return blocks, blocks_to_normalized_text(blocks)
