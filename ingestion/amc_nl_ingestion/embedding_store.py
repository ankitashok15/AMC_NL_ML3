"""Persist §4.3 embeddings (vectors + manifest) and merge metadata.json."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

VECTORS_FILENAME = "vectors.npz"
MANIFEST_FILENAME = "embedding_manifest.json"


def vectors_path(scheme_dir: Path) -> Path:
    return scheme_dir / VECTORS_FILENAME


def manifest_path(scheme_dir: Path) -> Path:
    return scheme_dir / MANIFEST_FILENAME


def remove_embedding_artifacts(scheme_dir: Path) -> None:
    """Drop vectors when chunks are invalidated (failed fetch / re-run without chunks)."""
    vp = vectors_path(scheme_dir)
    mp = manifest_path(scheme_dir)
    if vp.exists():
        vp.unlink()
    if mp.exists():
        mp.unlink()


def save_scheme_embeddings(
    scheme_dir: Path,
    *,
    vectors: np.ndarray,
    chunk_ids: list[str],
    model_id: str,
    embedding_dim: int,
    parent_content_hash: str,
    normalized_l2: bool,
) -> None:
    """Write vectors.npz (float32) + embedding_manifest.json."""
    scheme_dir.mkdir(parents=True, exist_ok=True)
    ids_arr = np.array(chunk_ids, dtype=object)
    np.savez_compressed(
        vectors_path(scheme_dir),
        vectors=np.asarray(vectors, dtype=np.float32),
        chunk_ids=ids_arr,
    )
    manifest = {
        "model_id": model_id,
        "embedding_dim": embedding_dim,
        "normalize_embeddings_l2": normalized_l2,
        "chunk_count": len(chunk_ids),
        "parent_content_hash": parent_content_hash,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "vectors_file": VECTORS_FILENAME,
    }
    manifest_path(scheme_dir).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def merge_phase_4_3_metadata(metadata_path: Path, phase_4_3: dict[str, Any]) -> None:
    """Merge `phase_4_3` key into existing metadata.json."""
    meta = json.loads(metadata_path.read_text(encoding="utf-8"))
    meta["phase_4_3"] = phase_4_3
    metadata_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def pop_phase_4_3_metadata(metadata_path: Path) -> None:
    """Remove phase_4_3 if present (cleanup)."""
    if not metadata_path.is_file():
        return
    meta = json.loads(metadata_path.read_text(encoding="utf-8"))
    meta.pop("phase_4_3", None)
    metadata_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def merge_phase_4_4_metadata(metadata_path: Path, phase_4_4: dict[str, Any]) -> None:
    """Merge `phase_4_4` key into existing metadata.json (Chroma Cloud sync)."""
    meta = json.loads(metadata_path.read_text(encoding="utf-8"))
    meta["phase_4_4"] = phase_4_4
    metadata_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
