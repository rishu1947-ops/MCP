"""Benchmarks dashboard — semantic cache stats and system health."""
from __future__ import annotations

import streamlit as st

from utils.api_client import get_health, get_stats

st.set_page_config(page_title="Synapse — Benchmarks", page_icon="📊", layout="wide")
st.title("📊 Benchmarks")

health = get_health()
stats = get_stats()

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("System Status", health.get("status", "unknown"))
with col2:
    redis_ok = health.get("redis", False)
    st.metric("Redis", "🟢 connected" if redis_ok else "🔴 down")
with col3:
    agent_ok = health.get("agent_service", False)
    st.metric("Agent Service", "🟢 connected" if agent_ok else "🔴 down")

st.divider()

st.subheader("Semantic Cache Performance")

cache = stats.get("semantic_cache", {})
if cache:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Queries", cache.get("total_queries", 0))
    c2.metric("Cache Hits", cache.get("hits", 0))
    c3.metric("Cache Misses", cache.get("misses", 0))
    c4.metric("Hit Rate", f"{cache.get('hit_rate_pct', 0)}%")

    st.caption(
        f"Cached entries in Redis: {cache.get('cached_entries', 0)} · "
        "Similarity threshold: 0.92"
    )
else:
    st.info("No cache statistics yet — run some queries first.")

st.divider()
st.caption(
    "Run `make benchmark` from the project root for a full latency + "
    "cache-hit-rate report saved to `benchmarks/results/`."
)
