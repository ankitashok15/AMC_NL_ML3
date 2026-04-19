"""Central logging configuration for corpus ingestion / local scheduler runs."""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from pathlib import Path


_LOG_FMT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FMT = "%Y-%m-%d %H:%M:%S"


def configure_ingestion_logging(
    *,
    log_file: Path | None = None,
    verbose: bool = False,
) -> Path | None:
    """
    Attach file + stderr handlers to the ``amc_nl_ingestion`` logger tree.

    Returns the resolved log file path if file logging was enabled, else ``None``.
    """
    pkg = logging.getLogger("amc_nl_ingestion")
    pkg.handlers.clear()
    pkg.setLevel(logging.DEBUG if verbose else logging.INFO)
    pkg.propagate = False

    formatter = logging.Formatter(_LOG_FMT, datefmt=_DATE_FMT)

    stderr = logging.StreamHandler(sys.stderr)
    stderr.setFormatter(formatter)
    stderr.setLevel(logging.DEBUG if verbose else logging.INFO)
    pkg.addHandler(stderr)

    resolved: Path | None = None
    if log_file is not None:
        log_file = log_file.resolve()
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(formatter)
        fh.setLevel(logging.DEBUG if verbose else logging.INFO)
        pkg.addHandler(fh)
        resolved = log_file

    # Reduce noise from HTTP stack
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    return resolved


def default_scheduler_log_path(log_dir: Path) -> Path:
    """``scheduler-YYYYMMDD-HHMMSS.log`` under ``log_dir``."""
    log_dir = log_dir.resolve()
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    return log_dir / f"scheduler-{ts}.log"
