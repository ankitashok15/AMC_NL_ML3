"""FastAPI application — static UI + REST API (`docs/rag-architecture.md` §10)."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from amc_nl_api.serialization import orchestrator_to_json, turns_to_json
from amc_nl_api.static_config import build_ui_config
from amc_nl_api.state import ApiState
from amc_nl_api.thread_ids import create_thread_id, validate_thread_id


class ThreadCreateResponse(BaseModel):
    thread_id: str


class MessageIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=16000)


@lru_cache
def _static_dir() -> Path:
    return Path(__file__).resolve().parent / "static"


def _get_api(request: Request) -> ApiState:
    return request.app.state.api


def create_app(state: ApiState | None = None) -> FastAPI:
    api_state = state or ApiState()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.api = api_state
        yield

    app = FastAPI(
        title="AMC NL FAQ Assistant API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.api = api_state

    @app.get("/api/config")
    def get_config() -> dict:
        return build_ui_config()

    @app.post("/api/threads", response_model=ThreadCreateResponse)
    def create_thread(request: Request) -> ThreadCreateResponse:
        st: ApiState = request.app.state.api
        tid = create_thread_id()
        st.register(tid)
        return ThreadCreateResponse(thread_id=tid)

    @app.get("/api/threads")
    def list_threads(request: Request) -> dict:
        st: ApiState = request.app.state.api
        return {"threads": [{"thread_id": tid} for tid in st.list_thread_ids()]}

    @app.delete("/api/threads/{thread_id}", status_code=204)
    def delete_thread(thread_id: str, request: Request) -> None:
        st: ApiState = request.app.state.api
        if not validate_thread_id(thread_id):
            raise HTTPException(status_code=400, detail="invalid_thread_id")
        if thread_id not in st:
            raise HTTPException(status_code=404, detail="thread_not_found")
        st.delete(thread_id)

    @app.get("/api/threads/{thread_id}/messages")
    def get_messages(thread_id: str, request: Request) -> dict:
        st: ApiState = request.app.state.api
        if not validate_thread_id(thread_id):
            raise HTTPException(status_code=400, detail="invalid_thread_id")
        if thread_id not in st:
            raise HTTPException(status_code=404, detail="thread_not_found")
        turns = st.orchestrator.sessions.history(thread_id)
        return {"messages": turns_to_json(turns)}

    @app.post("/api/threads/{thread_id}/messages")
    def post_message(
        thread_id: str,
        msg: Annotated[MessageIn, Body()],
        api: Annotated[ApiState, Depends(_get_api)],
    ) -> JSONResponse:
        if not validate_thread_id(thread_id):
            raise HTTPException(status_code=400, detail="invalid_thread_id")
        if thread_id not in api:
            raise HTTPException(status_code=404, detail="thread_not_found")

        preview = os.environ.get("AMC_NL_API_CHUNK_PREVIEW", "0").lower() in (
            "1",
            "true",
            "yes",
            "on",
        )
        result = api.orchestrator.handle_turn(thread_id, msg.message)
        body = orchestrator_to_json(result, include_chunk_previews=preview)
        return JSONResponse(content=body)

    @app.get("/")
    def index() -> FileResponse:
        idx = _static_dir() / "index.html"
        if not idx.is_file():
            raise HTTPException(status_code=500, detail="static_ui_missing")
        return FileResponse(idx)

    static_path = _static_dir()
    if (static_path / "styles.css").is_file():
        app.mount("/static/ui", StaticFiles(directory=str(static_path)), name="ui_static")

    return app
