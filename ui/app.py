"""
Synapse — Main Streamlit entrypoint.
Live chat interface with real-time agent event streaming.
"""
from __future__ import annotations

import uuid

import streamlit as st

from utils.api_client import get_health, stream_query

st.set_page_config(
    page_title="Synapse — Multi-Agent Intelligence",
    page_icon="🧠",
    layout="wide",
)

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "history" not in st.session_state:
    st.session_state.history = []

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🧠 Synapse")
    st.caption("Multi-agent research intelligence platform")

    health = get_health()
    status = health.get("status", "unknown")
    color = {"ok": "🟢", "degraded": "🟡"}.get(status, "🔴")
    st.markdown(f"**System status:** {color} {status}")

    if st.button("New session", use_container_width=True):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.history = []
        st.rerun()

    st.divider()
    st.markdown(f"**Session:** `{st.session_state.session_id[:8]}`")
    max_sources = st.slider("Max sources", 3, 20, 10)

    st.divider()
    st.markdown("**Architecture**")
    st.caption(
        "UI → API Gateway → LangGraph Agents → Custom MCP Server\n\n"
        "Redis semantic cache + working memory · LangFuse observability"
    )

# ── Main chat interface ────────────────────────────────────────────────────────
st.title("Research Intelligence")

for turn in st.session_state.history:
    with st.chat_message(turn["role"]):
        st.markdown(turn["content"])

query = st.chat_input("Ask a research question...")

if query:
    st.session_state.history.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    with st.chat_message("assistant"):
        status_placeholder = st.empty()
        report_placeholder = st.empty()
        metrics_placeholder = st.empty()

        final_report = ""
        sources = []
        cache_hit = False
        latency_ms = 0
        agent_iterations = 0

        try:
            for event in stream_query(query, st.session_state.session_id, max_sources):
                event_type = event.get("event_type")
                content = event.get("content", {})

                if event_type == "thinking":
                    status_placeholder.info(f"💭 {content.get('message', '')}")

                elif event_type == "agent_handoff":
                    agent = content.get("agent", "")
                    reasoning = content.get("supervisor_reasoning", "")
                    status_placeholder.info(f"🔄 **{agent}** — {reasoning[:100]}")

                elif event_type == "tool_result":
                    agent = content.get("agent", "")
                    count = content.get("results_count", 0)
                    status_placeholder.info(f"🔧 {agent}: {count} result(s) gathered")

                elif event_type == "response":
                    final_report = content.get("report", "")
                    sources = content.get("sources", [])
                    cache_hit = content.get("cache_hit", False)
                    latency_ms = content.get("latency_ms", 0)
                    agent_iterations = content.get("agent_iterations", 0)

                    status_placeholder.empty()
                    report_placeholder.markdown(final_report)

                elif event_type == "error":
                    status_placeholder.error(f"❌ {content.get('error', 'Unknown error')}")

                elif event_type == "done":
                    cache_badge = "⚡ cached" if cache_hit else "🔄 fresh"
                    metrics_placeholder.caption(
                        f"{cache_badge} · {latency_ms:.0f}ms · "
                        f"{agent_iterations} agent step(s) · {len(sources)} source(s)"
                    )

        except Exception as e:
            status_placeholder.error(f"Connection error: {e}")

        if final_report:
            st.session_state.history.append({"role": "assistant", "content": final_report})
