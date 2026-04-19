"""Tests for §4.1 normalization (blocks + boilerplate stripping)."""

from __future__ import annotations

from amc_nl_ingestion.blocks import blocks_to_normalized_text
from amc_nl_ingestion.markdown_normalize import markdown_file_to_blocks
from amc_nl_ingestion.normalize_html import html_to_blocks, strip_boilerplate


def test_strip_nav_footer():
    html = """
    <html><body>
    <nav>Home About</nav>
    <main>
      <h1>Fund Name</h1>
      <p>Expense ratio 0.77%</p>
      <table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table>
    </main>
    <footer>Legal</footer>
    </body></html>
    """
    blocks = html_to_blocks(html)
    kinds = [b.kind for b in blocks]
    assert "heading" in kinds
    flat = blocks_to_normalized_text(blocks)
    assert "Fund Name" in flat
    assert "Expense ratio" in flat or "0.77" in flat
    assert "Home About" not in flat
    assert "Legal" not in flat


def test_markdown_headings_and_table():
    md = """Source URL: https://example.com
Title: X

# Heading One

Some paragraph.

| a | b |
| - | - |
| 1 | 2 |
"""
    blocks = markdown_file_to_blocks(md)
    assert any(b.kind == "heading" and "Heading One" in b.text for b in blocks)
    assert any(b.kind == "table" for b in blocks)


def test_strip_boilerplate_mutates_soup():
    from bs4 import BeautifulSoup

    soup = BeautifulSoup("<html><nav>x</nav><main>y</main></html>", "html.parser")
    strip_boilerplate(soup)
    assert soup.find("nav") is None
