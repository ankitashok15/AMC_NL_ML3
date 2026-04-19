"""§4.4 Chroma Cloud sync — mocked client (no Try Chroma calls)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from amc_nl_ingestion.chunking import ChunkRecord, chunks_to_json
from amc_nl_ingestion.chroma_sync import sync_scheme_chroma
from amc_nl_ingestion.embeddings import EmbedSchemeResult
from amc_nl_ingestion.embedding_store import save_scheme_embeddings


def _record(i: int = 0, *, scheme_id: str = "s1", phash: str = "hash1") -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"id{i}",
        chunk_index=i,
        text=f"hello world paragraph {i} with enough chars for chunk policy minimum length requirements here.",
        source_url="https://groww.in/test",
        scheme_id=scheme_id,
        scheme_name="Test Scheme",
        document_type="groww_scheme_page",
        amc_name="HDFC Mutual Fund",
        parent_content_hash=phash,
        fetched_at="2026-01-01T00:00:00Z",
    )


def _write_staging(scheme_dir: Path, *, parent_hash: str) -> None:
    scheme_dir.mkdir(parents=True, exist_ok=True)
    recs = [_record(0, phash=parent_hash), _record(1, phash=parent_hash)]
    (scheme_dir / "chunks.json").write_text(chunks_to_json(recs), encoding="utf-8")
    (scheme_dir / "metadata.json").write_text(
        json.dumps({"scheme_id": "s1", "source_url": "https://groww.in/test"}),
        encoding="utf-8",
    )
    vecs = np.ones((2, 1024), dtype=np.float32)
    save_scheme_embeddings(
        scheme_dir,
        vectors=vecs,
        chunk_ids=[r.chunk_id for r in recs],
        model_id="BAAI/bge-large-en-v1.5",
        embedding_dim=1024,
        parent_content_hash=parent_hash,
        normalized_l2=True,
    )


@patch.dict("os.environ", {"CHROMA_API_KEY": "test-key"}, clear=False)
@patch("amc_nl_ingestion.chroma_sync.create_cloud_client")
def test_sync_calls_delete_and_upsert(mock_create_client, tmp_path: Path):
    scheme_dir = tmp_path / "fund"
    _write_staging(scheme_dir, parent_hash="hash1")

    mock_coll = MagicMock()
    mock_client = MagicMock()
    mock_client.get_or_create_collection.return_value = mock_coll
    mock_create_client.return_value = mock_client

    er = EmbedSchemeResult(skipped=False, reason=None, chunks_embedded=2, model_id="m")
    r = sync_scheme_chroma(
        scheme_dir,
        scheme_id="s1",
        parent_content_hash="hash1",
        embed_result=er,
    )

    assert not r.skipped
    assert r.upserted == 2
    assert r.error is None
    mock_coll.delete.assert_called_once()
    assert mock_coll.upsert.call_count >= 1

    meta = json.loads((scheme_dir / "metadata.json").read_text(encoding="utf-8"))
    assert meta.get("phase_4_4", {}).get("upserted") == 2


def test_skip_when_no_api_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("CHROMA_API_KEY", "")
    scheme_dir = tmp_path / "fund"
    _write_staging(scheme_dir, parent_hash="h")

    er = EmbedSchemeResult(skipped=False, reason=None, chunks_embedded=2, model_id="m")
    r = sync_scheme_chroma(
        scheme_dir,
        scheme_id="s1",
        parent_content_hash="h",
        embed_result=er,
    )
    assert r.skipped
    assert r.reason == "chroma_credentials_missing"


def test_skip_when_embedding_skipped_unchanged_hash(tmp_path: Path):
    scheme_dir = tmp_path / "fund"
    scheme_dir.mkdir()
    (scheme_dir / "metadata.json").write_text("{}", encoding="utf-8")

    er = EmbedSchemeResult(
        skipped=True,
        reason="content_hash_unchanged",
        chunks_embedded=2,
        model_id="m",
    )
    r = sync_scheme_chroma(
        scheme_dir,
        scheme_id="s1",
        parent_content_hash="h",
        embed_result=er,
    )
    assert r.skipped
    assert r.reason == "embedding_skipped_unchanged_hash"


@patch.dict("os.environ", {"CHROMA_API_KEY": "k"}, clear=False)
@patch("amc_nl_ingestion.chroma_sync.create_cloud_client")
def test_force_chroma_sync_after_skip_embed(mock_create_client, tmp_path: Path):
    scheme_dir = tmp_path / "fund"
    _write_staging(scheme_dir, parent_hash="h")

    mock_coll = MagicMock()
    mock_create_client.return_value.get_or_create_collection.return_value = mock_coll

    er = EmbedSchemeResult(
        skipped=True,
        reason="skip_embed_flag",
        chunks_embedded=0,
        model_id="m",
    )
    r = sync_scheme_chroma(
        scheme_dir,
        scheme_id="s1",
        parent_content_hash="h",
        embed_result=er,
        force_chroma_sync=True,
    )
    assert not r.skipped
    assert r.upserted == 2
    mock_coll.upsert.assert_called()


@patch.dict("os.environ", {"CHROMA_API_KEY": "k"}, clear=False)
@patch("amc_nl_ingestion.chroma_sync.create_cloud_client")
def test_force_chroma_sync_after_unchanged_embed(mock_create_client, tmp_path: Path):
    scheme_dir = tmp_path / "fund"
    _write_staging(scheme_dir, parent_hash="h")

    mock_coll = MagicMock()
    mock_create_client.return_value.get_or_create_collection.return_value = mock_coll

    er = EmbedSchemeResult(
        skipped=True,
        reason="content_hash_unchanged",
        chunks_embedded=2,
        model_id="m",
    )
    r = sync_scheme_chroma(
        scheme_dir,
        scheme_id="s1",
        parent_content_hash="h",
        embed_result=er,
        force_chroma_sync=True,
    )
    assert not r.skipped
    assert r.upserted == 2
