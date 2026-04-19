"""Phase 10 HTTP API tests (FastAPI TestClient)."""

from __future__ import annotations

from unittest.mock import patch

from fastapi.testclient import TestClient

from amc_nl_api.app import create_app
from amc_nl_api.state import ApiState
from amc_nl_runtime.models import OrchestratorResult, RouteKind
from amc_nl_runtime.orchestrator import Orchestrator


def test_get_config():
    client = TestClient(create_app())
    r = client.get("/api/config")
    assert r.status_code == 200
    body = r.json()
    assert body["disclaimer"]
    assert len(body["example_questions"]) == 3
    assert len(body["schemes"]) >= 1


def test_thread_create_list_delete():
    client = TestClient(create_app())
    r = client.post("/api/threads")
    assert r.status_code == 200
    tid = r.json()["thread_id"]

    r = client.get("/api/threads")
    ids = [t["thread_id"] for t in r.json()["threads"]]
    assert tid in ids

    r = client.delete(f"/api/threads/{tid}")
    assert r.status_code == 204

    r = client.get("/api/threads")
    ids = [t["thread_id"] for t in r.json()["threads"]]
    assert tid not in ids


def test_post_message_requires_registered_thread():
    client = TestClient(create_app())
    fake_tid = "00000000-0000-4000-8000-000000000001"
    r = client.post(f"/api/threads/{fake_tid}/messages", json={"message": "hello"})
    assert r.status_code == 404


def test_post_message_mock_orchestrator():
    state = ApiState()

    def _fake_turn(self, thread_id: str, user_message: str) -> OrchestratorResult:
        return OrchestratorResult(
            reply_text="stub reply",
            citation_url="https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
            route=RouteKind.FACTUAL,
            scheme_id_filtered="hdfc-mid-cap-direct-growth",
        )

    with patch.object(Orchestrator, "handle_turn", _fake_turn):
        client = TestClient(create_app(state))
        tid = client.post("/api/threads").json()["thread_id"]
        r = client.post(f"/api/threads/{tid}/messages", json={"message": "expense ratio?"})
        assert r.status_code == 200
        body = r.json()
        assert body["reply_text"] == "stub reply"
        assert body["route"] == "factual"


def test_invalid_thread_id():
    client = TestClient(create_app())
    r = client.post("/api/threads/not-a-uuid/messages", json={"message": "x"})
    assert r.status_code == 400


def test_root_serves_ui():
    client = TestClient(create_app())
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers.get("content-type", "")
    assert b"HDFC scheme facts" in r.content
