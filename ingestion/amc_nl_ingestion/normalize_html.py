"""§4.1 HTML → structured blocks + readable text; strip boilerplate; preserve headings/tables."""

from __future__ import annotations

import re
from bs4 import BeautifulSoup, Tag

from amc_nl_ingestion.blocks import ContentBlock


_BOILERPLATE_TAGS = frozenset(
    {
        "script",
        "style",
        "noscript",
        "template",
        "iframe",
        "svg",
        "canvas",
        "meta",
        "link",
        "nav",
        "footer",
        "aside",
    }
)


def strip_boilerplate(soup: BeautifulSoup) -> None:
    """Remove chrome and inline noise (rag-architecture §4.1). Mutates soup."""
    for tag in soup.find_all(list(_BOILERPLATE_TAGS)):
        tag.decompose()
    # Headers often duplicate nav chrome on marketing sites — drop top header bars when safe.
    for hdr in soup.find_all("header"):
        hdr.decompose()
    for t in soup.find_all(attrs={"role": re.compile(r"navigation|contentinfo", re.I)}):
        t.decompose()


def _table_to_markdown(table: Tag) -> str:
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
        if cells:
            rows.append(cells)
    if not rows:
        return ""
    widths = max(len(r) for r in rows)
    padded = [r + [""] * (widths - len(r)) for r in rows]
    lines = ["| " + " | ".join(cells) + " |" for cells in padded]
    if len(lines) >= 2:
        sep = "| " + " | ".join("---" for _ in range(widths)) + " |"
        lines.insert(1, sep)
    return "\n".join(lines)


def _list_to_text(lst: Tag) -> str:
    items: list[str] = []
    for li in lst.find_all("li", recursive=False):
        t = li.get_text(separator=" ", strip=True)
        if t:
            items.append(t)
    if not items:
        for li in lst.find_all("li"):
            t = li.get_text(separator=" ", strip=True)
            if t:
                items.append(t)
    return "\n".join(f"• {x}" if not x.startswith("•") else x for x in items)


def _main_root(soup: BeautifulSoup) -> Tag:
    root = soup.find("main")
    if root:
        return root
    root = soup.find("article")
    if root:
        return root
    rid = soup.find(id=re.compile(r"main|content|root", re.I))
    if isinstance(rid, Tag):
        return rid
    body = soup.body
    if isinstance(body, Tag):
        return body
    return soup if isinstance(soup, Tag) else soup.new_tag("div")


def html_to_blocks(html: str) -> list[ContentBlock]:
    """
    Parse HTML into ordered blocks (chunking-embeddings-architecture §2.3).
    Headings / paragraphs / markdown-style tables / bullet lists.
    """
    soup = BeautifulSoup(html, "html.parser")
    strip_boilerplate(soup)
    root = _main_root(soup)

    blocks: list[ContentBlock] = []
    seen: set[int] = set()

    candidates = root.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "table", "ul", "ol"], recursive=True)

    for el in candidates:
        if id(el) in seen:
            continue
        if not isinstance(el, Tag):
            continue
        if el.find_parent("table"):
            continue
        if el.name == "p" and el.find_parent(["ul", "ol"]):
            continue
        if el.name in ("ul", "ol") and el.find_parent(["ul", "ol"]):
            continue

        seen.add(id(el))

        if el.name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(el.name[1])
            text = el.get_text(separator=" ", strip=True)
            if text:
                blocks.append(ContentBlock(kind="heading", text=text, heading_level=level))
            continue

        if el.name == "table":
            md = _table_to_markdown(el)
            if md.strip():
                blocks.append(ContentBlock(kind="table", text=md))
            continue

        if el.name in ("ul", "ol"):
            lt = _list_to_text(el)
            if lt.strip():
                blocks.append(ContentBlock(kind="list", text=lt))
            continue

        if el.name == "p":
            text = el.get_text(separator=" ", strip=True)
            if len(text) >= 2:
                blocks.append(ContentBlock(kind="paragraph", text=text))

    return blocks


def html_to_normalized_pipeline(html: str) -> tuple[list[ContentBlock], str]:
    """Full §4.1 normalization: blocks + canonical flat text for hashing."""
    from amc_nl_ingestion.blocks import blocks_to_normalized_text

    blocks = html_to_blocks(html)
    if not blocks:
        # Fallback: visible text only (legacy path) if structure parse yielded nothing
        soup = BeautifulSoup(html, "html.parser")
        strip_boilerplate(soup)
        text = soup.get_text(separator="\n")
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        blob = "\n".join(lines)
        blob = re.sub(r"\n{3,}", "\n\n", blob).strip()
        if blob:
            blocks = [ContentBlock(kind="paragraph", text=blob)]
        return blocks, blocks_to_normalized_text(blocks)

    return blocks, blocks_to_normalized_text(blocks)
