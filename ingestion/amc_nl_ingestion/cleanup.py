"""Remove stale ingestion artifacts before a scheduled run — keep only current corpus + recent logs."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

SCHEDULER_LOG_PREFIX = "scheduler-"
SCHEDULER_LOG_SUFFIX = ".log"


def prune_orphan_scheme_snapshots(snapshot_root: Path, allowed_scheme_ids: frozenset[str]) -> list[str]:
    """
    Delete ``snapshot_root/<dir>`` when ``dir`` is not in ``allowed_scheme_ids``.

    Only removes **direct** subdirectories (expected layout: one folder per ``scheme_id``).
    Returns list of removed directory names.
    """
    snapshot_root = snapshot_root.resolve()
    if not snapshot_root.is_dir():
        return []

    removed: list[str] = []
    for p in snapshot_root.iterdir():
        if not p.is_dir():
            continue
        name = p.name
        if name.startswith("."):
            continue
        if name in allowed_scheme_ids:
            continue
        shutil.rmtree(p)
        removed.append(name)
        logger.info("Removed orphan snapshot directory: %s", p)

    return removed


def prune_old_scheduler_logs(log_dir: Path, *, keep: int = 10) -> list[Path]:
    """
    Keep the ``keep`` newest ``scheduler-*.log`` files (by mtime); delete the rest.

    Returns list of deleted paths.
    """
    log_dir = log_dir.resolve()
    if not log_dir.is_dir() or keep < 1:
        return []

    logs = sorted(
        (
            p
            for p in log_dir.iterdir()
            if p.is_file()
            and p.name.startswith(SCHEDULER_LOG_PREFIX)
            and p.name.endswith(SCHEDULER_LOG_SUFFIX)
        ),
        key=lambda x: x.stat().st_mtime,
        reverse=True,
    )

    deleted: list[Path] = []
    for p in logs[keep:]:
        p.unlink(missing_ok=True)
        deleted.append(p)
        logger.info("Removed old scheduler log: %s", p)

    return deleted


def resolve_scheduler_log_dir_for_cleanup(
    snapshot_root: Path,
    explicit: Path | None,
) -> Path | None:
    """Infer ``…/logs`` sibling to ``…/data`` when snapshots live under ``…/data/snapshots``."""
    if explicit is not None:
        return explicit.resolve()

    snap = snapshot_root.resolve()
    if snap.name == "snapshots" and snap.parent.name == "data":
        return snap.parent.parent / "logs"
    return None
