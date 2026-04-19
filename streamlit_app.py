"""
Streamlit UI for the AMC NL mutual fund FAQ assistant (same orchestrator as Phase 10 FastAPI).

Deploy on Streamlit Community Cloud with main file path: streamlit_app.py
"""

from __future__ import annotations

import re
import uuid

import streamlit as st

from amc_nl_api.static_config import build_ui_config
from amc_nl_runtime.orchestrator import Orchestrator

try:
    from amc_nl_privacy.threads import new_thread_id as _new_thread_id
except ImportError:

    def _new_thread_id() -> str:
        return str(uuid.uuid4())


def _welcome_html(md: str) -> str:
    esc = md.replace("&", "&amp;").replace("<", "&lt;")
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc)


@st.cache_resource
def _orchestrator() -> Orchestrator:
    return Orchestrator()


def main() -> None:
    st.set_page_config(
        page_title="HDFC scheme facts — AMC NL",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    orch = _orchestrator()
    cfg = build_ui_config()

    if "thread_id" not in st.session_state:
        st.session_state.thread_id = _new_thread_id()
    if "msgs" not in st.session_state:
        st.session_state.msgs = []

    with st.sidebar:
        st.header("Chats")
        if st.button("New chat", type="primary"):
            st.session_state.thread_id = _new_thread_id()
            st.session_state.msgs = []
            st.rerun()
        st.caption(f"Thread `{st.session_state.thread_id[:8]}…`")

    st.title("HDFC scheme facts")
    st.caption(cfg["disclaimer"])
    st.markdown(_welcome_html(cfg["welcome_markdown"]), unsafe_allow_html=True)

    st.subheader("Try an example")
    cols = st.columns(min(3, len(cfg["example_questions"])))
    for i, q in enumerate(cfg["example_questions"][:3]):
        label = q if len(q) <= 42 else q[:39] + "…"
        if cols[i].button(label, key=f"ex_{i}"):
            with st.spinner("Thinking…"):
                result = orch.handle_turn(st.session_state.thread_id, q)
            st.session_state.msgs.append(("user", q))
            st.session_state.msgs.append(("assistant", result.reply_text))
            st.rerun()

    for role, text in st.session_state.msgs:
        with st.chat_message(role):
            st.markdown(text)

    if prompt := st.chat_input("Ask about expense ratio, loads, or minimums…"):
        with st.spinner("Thinking…"):
            result = orch.handle_turn(st.session_state.thread_id, prompt)
        st.session_state.msgs.append(("user", prompt))
        st.session_state.msgs.append(("assistant", result.reply_text))
        st.rerun()


if __name__ == "__main__":
    main()
