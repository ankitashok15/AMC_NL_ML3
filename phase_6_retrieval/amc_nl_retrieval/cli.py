"""Smoke test: run Phase 6 retrieval pipeline once (requires Chroma + BGE like Phase 5)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from amc_nl_retrieval.evidence import EvidenceStatus
from amc_nl_retrieval.pipeline import retrieve_for_turn


def _env() -> None:
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / ".env", encoding="utf-8-sig")


def main() -> None:
    _env()
    p = argparse.ArgumentParser(description="Phase 6 retrieval pipeline (dense + rerank + pack).")
    p.add_argument("--message", "-m", required=True)
    p.add_argument("--scheme-id", default=None, help="Optional scheme_id metadata filter")
    args = p.parse_args()

    chunks, status = retrieve_for_turn(args.message, args.scheme_id)
    out = {
        "evidence_status": status.value if isinstance(status, EvidenceStatus) else str(status),
        "chunk_count": len(chunks),
        "chunks": [
            {
                "chunk_id": c.chunk_id,
                "scheme_id": c.scheme_id,
                "distance": c.distance,
                "source_url": c.source_url,
                "text_preview": (c.text[:200] + "…") if len(c.text) > 200 else c.text,
            }
            for c in chunks
        ],
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
