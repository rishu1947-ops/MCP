"""LangFuse tracing — wraps agent runs with full span instrumentation."""
from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

import structlog
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from synapse_agents.config import settings

logger = structlog.get_logger(__name__)


def _make_langfuse() -> Langfuse | None:
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        logger.warning("langfuse_disabled", reason="Missing public/secret keys in .env")
        return None
    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )


# Module-level singleton
_langfuse: Langfuse | None = _make_langfuse()


def get_callback_handler(
    session_id: str,
    query: str,
    cache_hit: bool = False,
) -> CallbackHandler | None:
    """
    Returns a LangFuse CallbackHandler for LangGraph config injection.
    Automatically traces all LLM calls, tool calls, and chain steps.
    """
    if _langfuse is None:
        return None

    try:
        handler = CallbackHandler(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
            session_id=session_id,
            metadata={
                "cache_hit": cache_hit,
                "query_preview": query[:100],
            },
        )
        return handler
    except Exception as e:
        logger.warning("langfuse_handler_init_failed", error=str(e))
        return None


def trace_mcp_tool_call(
    trace_id: str | None,
    tool_name: str,
    input_args: dict[str, Any],
    result: str,
    latency_ms: float,
) -> None:
    """Manually record an MCP tool call span — not captured by LangChain callbacks."""
    if _langfuse is None or trace_id is None:
        return
    try:
        span = _langfuse.span(
            trace_id=trace_id,
            name=f"mcp_tool:{tool_name}",
            input=input_args,
            output={"result_preview": result[:200]},
            metadata={"latency_ms": round(latency_ms, 2)},
        )
        span.end()
    except Exception as e:
        logger.warning("langfuse_span_failed", tool=tool_name, error=str(e))


def flush() -> None:
    """Call at service shutdown to ensure all events are sent."""
    if _langfuse:
        _langfuse.flush()
