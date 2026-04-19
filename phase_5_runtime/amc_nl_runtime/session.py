"""§5.1 — per-thread conversation state (process-local; swap for Redis in production)."""

from __future__ import annotations

from collections import defaultdict

from amc_nl_runtime.models import ChatTurn


class SessionStore:
    """Opaque thread id → recent turns; no cross-thread leakage."""

    def __init__(self, max_turns: int = 20) -> None:
        self._max_turns = max_turns
        self._threads: dict[str, list[ChatTurn]] = defaultdict(list)
        self._last_retrieval_debug: dict[str, list[str]] = defaultdict(list)

    def append(self, thread_id: str, role: str, content: str) -> None:
        hist = self._threads[thread_id]
        hist.append(ChatTurn(role=role, content=content))
        if len(hist) > self._max_turns:
            del hist[: len(hist) - self._max_turns]

    def history(self, thread_id: str) -> list[ChatTurn]:
        return list(self._threads.get(thread_id, []))

    def set_last_chunk_ids(self, thread_id: str, chunk_ids: list[str]) -> None:
        self._last_retrieval_debug[thread_id] = chunk_ids[-20:]

    def last_chunk_ids(self, thread_id: str) -> list[str]:
        return list(self._last_retrieval_debug.get(thread_id, []))

    def clear_thread(self, thread_id: str) -> None:
        """Remove all turns and debug metadata for a thread (§10 thread lifecycle)."""
        self._threads.pop(thread_id, None)
        self._last_retrieval_debug.pop(thread_id, None)
