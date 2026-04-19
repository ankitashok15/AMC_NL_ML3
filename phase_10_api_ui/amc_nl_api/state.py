"""Process-local API state: orchestrator + registered thread ids."""

from __future__ import annotations

from collections import OrderedDict

from amc_nl_runtime.orchestrator import Orchestrator


class ApiState:
    """§10 — thread registry and shared orchestrator (swap orchestrator store for Redis later)."""

    def __init__(self, orchestrator: Orchestrator | None = None) -> None:
        self.orchestrator = orchestrator or Orchestrator()
        self._threads: OrderedDict[str, None] = OrderedDict()

    def register(self, thread_id: str) -> None:
        self._threads.pop(thread_id, None)
        self._threads[thread_id] = None

    def delete(self, thread_id: str) -> None:
        self._threads.pop(thread_id, None)
        self.orchestrator.sessions.clear_thread(thread_id)

    def list_thread_ids(self) -> list[str]:
        return list(self._threads.keys())

    def __contains__(self, thread_id: str) -> bool:
        return thread_id in self._threads
