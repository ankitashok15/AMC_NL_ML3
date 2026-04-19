"""Curated corpus — keep in sync with ingestion/amc_nl_ingestion/corpus.py (rag-architecture §3.1)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SchemeDocument:
    scheme_id: str
    scheme_name: str
    source_url: str
    amc_name: str = "HDFC Mutual Fund"
    document_type: str = "groww_scheme_page"


CORPUS: tuple[SchemeDocument, ...] = (
    SchemeDocument(
        scheme_id="hdfc-mid-cap-direct-growth",
        scheme_name="HDFC Mid-Cap Fund – Direct – Growth",
        source_url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
    ),
    SchemeDocument(
        scheme_id="hdfc-small-cap-direct-growth",
        scheme_name="HDFC Small Cap Fund – Direct – Growth",
        source_url="https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth",
    ),
    SchemeDocument(
        scheme_id="hdfc-multi-cap-direct-growth",
        scheme_name="HDFC Multi Cap Fund – Direct – Growth",
        source_url="https://groww.in/mutual-funds/hdfc-multi-cap-fund-direct-growth",
    ),
    SchemeDocument(
        scheme_id="hdfc-large-cap-direct-growth",
        scheme_name="HDFC Large Cap Fund – Direct – Growth",
        source_url="https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth",
    ),
    SchemeDocument(
        scheme_id="hdfc-large-and-mid-cap-direct-growth",
        scheme_name="HDFC Large and Mid Cap Fund – Direct – Growth",
        source_url="https://groww.in/mutual-funds/hdfc-large-and-mid-cap-fund-direct-growth",
    ),
)


def corpus_urls_allowlist() -> frozenset[str]:
    return frozenset(d.source_url for d in CORPUS)


def scheme_by_id() -> dict[str, SchemeDocument]:
    return {d.scheme_id: d for d in CORPUS}
