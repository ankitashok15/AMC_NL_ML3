"""Cleanup helpers — orphan snapshots and scheduler log rotation."""

from __future__ import annotations

import time

from amc_nl_ingestion.cleanup import (
    prune_old_scheduler_logs,
    prune_orphan_scheme_snapshots,
    resolve_scheduler_log_dir_for_cleanup,
)


def test_prune_orphan_scheme_snapshots(tmp_path):
    (tmp_path / "hdfc-mid-cap-direct-growth").mkdir()
    (tmp_path / "legacy-old-scheme").mkdir()
    (tmp_path / "run_summary.json").write_text("{}", encoding="utf-8")

    removed = prune_orphan_scheme_snapshots(
        tmp_path,
        frozenset({"hdfc-mid-cap-direct-growth"}),
    )

    assert set(removed) == {"legacy-old-scheme"}
    assert (tmp_path / "hdfc-mid-cap-direct-growth").is_dir()
    assert not (tmp_path / "legacy-old-scheme").exists()
    assert (tmp_path / "run_summary.json").is_file()


def test_prune_old_scheduler_logs_keeps_newest(tmp_path):
    logs = []
    for i in range(5):
        p = tmp_path / f"scheduler-{i}.log"
        p.write_text("x", encoding="utf-8")
        logs.append(p)
        time.sleep(0.002)

    deleted = prune_old_scheduler_logs(tmp_path, keep=2)

    remaining = sorted(tmp_path.glob("scheduler-*.log"))
    assert len(remaining) == 2
    assert len(deleted) == 3


def test_resolve_scheduler_log_dir_explicit(tmp_path):
    explicit = tmp_path / "custom_logs"
    assert resolve_scheduler_log_dir_for_cleanup(tmp_path / "ignored", explicit) == explicit.resolve()


def test_resolve_scheduler_log_dir_inference(tmp_path):
    snap_root = tmp_path / "data" / "snapshots"
    snap_root.mkdir(parents=True)
    inferred = resolve_scheduler_log_dir_for_cleanup(snap_root, None)
    assert inferred == tmp_path / "logs"
