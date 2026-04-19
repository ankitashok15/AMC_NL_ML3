"""Token counting aligned with BGE (`BAAI/bge-large-en-v1.5`) — same tokenizer as embedding (chunking §2.4)."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Callable

from amc_nl_ingestion.embedding_config import embedding_model_id

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _tokenizer():
    from transformers import AutoTokenizer

    mid = embedding_model_id()
    logger.info("Loading tokenizer for embedding/chunk alignment: %s", mid)
    return AutoTokenizer.from_pretrained(mid)


def count_tokens(text: str) -> int:
    if not text:
        return 0
    tok = _tokenizer()
    return len(tok.encode(text, add_special_tokens=False))


def encode_ids(text: str) -> list[int]:
    tok = _tokenizer()
    return tok.encode(text, add_special_tokens=False)


def decode_ids(ids: list[int]) -> str:
    tok = _tokenizer()
    return tok.decode(ids, skip_special_tokens=True)


def token_counter() -> tuple[
    Callable[[str], int],
    Callable[[str], list[int]],
    Callable[[list[int]], str],
]:
    """(count_tokens, encode_ids, decode_ids) using the BGE tokenizer."""

    def count(t: str) -> int:
        return 0 if not t else count_tokens(t)

    def encode(t: str) -> list[int]:
        return encode_ids(t)

    def decode(ids: list[int]) -> str:
        return decode_ids(ids)

    return count, encode, decode


def clear_tokenizer_cache() -> None:
    """For tests that switch AMC_NL_EMBEDDING_MODEL_ID."""
    _tokenizer.cache_clear()
