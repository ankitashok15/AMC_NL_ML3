"""§4.3 embedding persistence (mocked SentenceTransformer — no large model download)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from amc_nl_ingestion.chunking import ChunkRecord
from amc_nl_ingestion.embeddings import clear_sentence_transformer_cache, embed_scheme_snapshot
from amc_nl_ingestion.embedding_store import manifest_path, vectors_path


@pytest.fixture(autouse=True)
def _clear_st_cache():
    clear_sentence_transformer_cache()
    yield
    clear_sentence_transformer_cache()


def _dummy_record(i: int = 0) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"id{i}",
        chunk_index=i,
        text=f"hello world paragraph {i} with enough chars for chunk policy minimum length requirements here.",
        source_url="https://groww.in/test",
        scheme_id="test-scheme",
        scheme_name="Test Scheme",
        document_type="groww_scheme_page",
        amc_name="HDFC Mutual Fund",
        parent_content_hash="deadbeef",
        fetched_at="2026-01-01T00:00:00Z",
    )


@patch("sentence_transformers.SentenceTransformer")
def test_embed_writes_vectors_npz(mock_cls, tmp_path: Path):
    mock_model = MagicMock()
    mock_cls.return_value = mock_model
    mock_model.encode.return_value = np.ones((2, 1024), dtype=np.float32)
    mock_model.get_sentence_embedding_dimension.return_value = 1024
    mock_model.tokenizer.encode.side_effect = lambda text, **kw: list(range(min(50, max(5, len(text) // 3))))

    scheme_dir = tmp_path / "fund"
    scheme_dir.mkdir()
    (scheme_dir / "metadata.json").write_text('{"scheme_id":"x"}', encoding="utf-8")

    records = [_dummy_record(0), _dummy_record(1)]
    er = embed_scheme_snapshot(
        scheme_dir,
        records,
        parent_content_hash="deadbeef",
        content_changed_vs_previous=True,
        force_embed=True,
    )

    assert not er.skipped
    assert er.chunks_embedded == 2
    assert vectors_path(scheme_dir).is_file()
    assert manifest_path(scheme_dir).is_file()

    meta = scheme_dir.joinpath("metadata.json").read_text(encoding="utf-8")
    assert "phase_4_3" in meta
    assert '"skipped": false' in meta


def test_skip_embed_flag(tmp_path: Path):
    scheme_dir = tmp_path / "s"
    scheme_dir.mkdir()
    (scheme_dir / "metadata.json").write_text("{}", encoding="utf-8")

    er = embed_scheme_snapshot(
        scheme_dir,
        [_dummy_record()],
        parent_content_hash="x",
        content_changed_vs_previous=True,
        skip_embed=True,
    )
    assert er.skipped
    assert er.reason == "skip_embed_flag"
