"""Traces page — links to LangFuse for detailed observability."""
from __future__ import annotations

import os

import streamlit as st

st.set_page_config(page_title="Synapse — Traces", page_icon="🔍", layout="wide")
st.title("🔍 Agent Traces")

langfuse_host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

st.markdown(
    f"""
Full agent execution traces — including per-tool MCP call latency, LLM token
usage, and cache hit/miss decisions — are recorded in LangFuse.

**[Open LangFuse Dashboard →]({langfuse_host})**

Each trace shows:
- Supervisor routing decisions with reasoning
- Every MCP tool call (search_arxiv, search_news, scrape_url, etc.) with latency
- LLM calls per agent node with token counts
- The full researcher → analyst → synthesizer → critic flow
"""
)

st.divider()
st.caption(
    "LangFuse requires `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` "
    "set in `.env` to record traces."
)
