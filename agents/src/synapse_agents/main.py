"""
Agent Service — FastAPI app exposing the LangGraph pipeline over SSE.

Endpoints:
  POST /run         Run an agent query, stream events back via SSE
  GET  /health      Health + readiness check
  GET  /stats       Redis cache + agent run stats
"""
from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import redis.asyncio as aioredis
import structlog
import uvicorn
from fastapi import FastAPI, HTTPException
from sse_starlette.sse import EventSourceResponse

from synapse_agents.config import settings
from synapse_agents.graph.builder import build_graph, get_initial_state
from synapse_agents.memory.redis_store import RedisMemoryStore
from synapse_agents.memory.semantic_cache import SemanticCache
from synapse_agents.mcp_client.client import get_mcp_tools
from synapse_agents.observability.langfuse_tracer import flush, get_callback_handler
from synapse_shared.exceptions import AgentTimeoutError
from synapse_shared.logging import setup_logging
from synapse_shared.models import AgentEvent, AgentRunRequest, EventType, IntelligenceReport

logger = structlog.get_logger(__name__)

# ── App lifecycle ─────────────────────────────────────────────────────────────

_redis: aioredis.Redis | None = None
_memory_store: RedisMemoryStore | None = None
_semantic_cache: SemanticCache | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    global _redis, _memory_store, _semantic_cache
    setup_logging(level=settings.log_level, fmt=settings.log_format)

    _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    _memory_store = RedisMemoryStore(_redis)
    _semantic_cache = SemanticCache(_redis)

    logger.info("agent_service_started", mcp_url=settings.mcp_server_url)
    yield

    flush()
    if _redis:
        await _redis.aclose()
    logger.info("agent_service_stopped")


app = FastAPI(
    title="Synapse Agent Service",
    version="0.1.0",
    lifespan=lifespan,
)


# ── Run endpoint (SSE streaming) ──────────────────────────────────────────────

@app.post("/run")
async def run_agent(request: AgentRunRequest) -> EventSourceResponse:
    """Run the multi-agent pipeline and stream events back in real-time."""

    async def event_stream() -> AsyncGenerator[dict, None]:
        start_time = time.monotonic()
        session_id = request.session_id

        try:
            # Check semantic cache first
            if _semantic_cache:
                cached = await _semantic_cache.get(request.query)
                if cached:
                    yield _event(EventType.RESPONSE, {"report": cached, "cache_hit": True}, session_id)
                    yield _event(EventType.DONE, {"latency_ms": round((time.monotonic() - start_time) * 1000, 2)}, session_id)
                    return

            yield _event(EventType.THINKING, {"message": "Loading MCP tools..."}, session_id)

            # Load MCP tools fresh per run
            tools = await get_mcp_tools()

            yield _event(
                EventType.THINKING,
                {"message": f"Loaded {len(tools)} tools. Starting research pipeline..."},
                session_id,
            )

            # Build graph + initial state
            graph = build_graph(tools)
            initial_state = get_initial_state(request.query, session_id, request.max_sources)

            # Inject memory from previous turns
            if _memory_store:
                prior_messages = await _memory_store.get_messages(session_id)
                if prior_messages:
                    initial_state["messages"] = prior_messages + initial_state["messages"]

            # LangFuse callback handler
            lf_handler = get_callback_handler(session_id=session_id, query=request.query)
            run_config: dict = {"callbacks": [lf_handler]} if lf_handler else {}

            # Stream graph events
            agent_iterations = 0
            final_state = None

            async for chunk in graph.astream(initial_state, config=run_config):
                node_name = list(chunk.keys())[0]
                node_state = chunk[node_name]
                agent_iterations += 1

                yield _event(
                    EventType.AGENT_HANDOFF,
                    {
                        "agent": node_name,
                        "iteration": agent_iterations,
                        "supervisor_reasoning": node_state.get("supervisor_reasoning", ""),
                    },
                    session_id,
                )

                if node_state.get("research_results"):
                    yield _event(
                        EventType.TOOL_RESULT,
                        {
                            "agent": node_name,
                            "results_count": len(node_state["research_results"]),
                        },
                        session_id,
                    )

                final_state = node_state

            # Collect final report from the last state with it
            report = ""
            sources = []
            if final_state:
                report = final_state.get("final_report") or ""
                sources = [s.model_dump() for s in final_state.get("sources", [])]

            latency_ms = round((time.monotonic() - start_time) * 1000, 2)

            # Cache the result
            if report and _semantic_cache:
                await _semantic_cache.set(request.query, report)

            # Persist memory
            if _memory_store and final_state:
                await _memory_store.add_messages(session_id, final_state.get("messages", []))

            yield _event(
                EventType.RESPONSE,
                {
                    "report": report,
                    "sources": sources,
                    "latency_ms": latency_ms,
                    "agent_iterations": agent_iterations,
                    "cache_hit": False,
                },
                session_id,
            )
            yield _event(EventType.DONE, {"latency_ms": latency_ms}, session_id)

        except Exception as e:
            logger.error("agent_run_error", session_id=session_id, error=str(e), exc_info=True)
            yield _event(EventType.ERROR, {"error": str(e)}, session_id)

    return EventSourceResponse(event_stream())


def _event(event_type: EventType, data: dict, session_id: str) -> dict:
    event = AgentEvent(
        event_type=event_type,
        content=data,
        session_id=session_id,
    )
    return {"event": event_type.value, "data": event.model_dump_json()}


# ── Health + stats ────────────────────────────────────────────────────────────

@app.get("/health")
async def health() -> dict:
    redis_ok = False
    if _redis:
        try:
            await _redis.ping()
            redis_ok = True
        except Exception:
            pass
    return {
        "status": "ok" if redis_ok else "degraded",
        "redis": redis_ok,
        "mcp_url": settings.mcp_server_url,
    }


@app.get("/stats")
async def stats() -> dict:
    cache_stats = {}
    if _semantic_cache:
        cache_stats = await _semantic_cache.get_stats()
    return {"semantic_cache": cache_stats}


if __name__ == "__main__":
    uvicorn.run(
        "synapse_agents.main:app",
        host=settings.host,
        port=settings.port,
        log_config=None,
    )
