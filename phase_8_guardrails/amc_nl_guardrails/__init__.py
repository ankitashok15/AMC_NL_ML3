"""Phase 8 — guardrails (rag-architecture.md §8)."""

from amc_nl_guardrails.pipeline import post_process_factual_answer
from amc_nl_guardrails.validation import validate_reply

__all__ = ["post_process_factual_answer", "validate_reply"]
__version__ = "0.1.0"
