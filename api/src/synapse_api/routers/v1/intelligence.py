"""
Intelligence query router — proxies to the agent service and streams SSE back.

This is the main public endpoint: POST /v1/intelligence/query
"""
from __future__ import annotations

import uuid
from typing import AsyncGenerator

import httpx
import structlog
from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse

from synapse_api.dependencies import get_http_client
from synapse_api.schemas.requests import QueryRequestBody

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/v1/intelligence", tags=["intelligence"])


@router.post("/query")
async def query_intelligence(
    body: QueryRequestBody,
    http_client: httpx.AsyncClient = Depends(get_http_client),
) -> EventSourceResponse:
    """
    Submit a research query. Streams back agent events in real-time via SSE:
      - thinking: agent status updates
      - agent_handoff: which agent is now active
      - tool_result: intermediate tool call results
      - response: final report
      - done: stream complete
      - error: something failed
    """
    session_id = body.session_id or str(uuid.uuid4())
    logger.info("intelligence_query_received", session_id=session_id, query=body.query[:80])

    async def proxy_stream() -> AsyncGenerator[dict, None]:
        try:
            async with http_client.stream(
                "POST",
                "/run",
                json={
                    "query": body.query,
                    "session_id": session_id,
                    "max_sources": body.max_sources,
                },
            ) as response:
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[len("data:") :].strip()
                    yield {"data": data}

        except httpx.ConnectError:
            logger.error("agent_service_unreachable")
            yield {"event": "error", "data": '{"error": "Agent service unreachable"}'}
        except Exception as e:
            logger.error("proxy_stream_error", error=str(e))
            yield {"event": "error", "data": f'{{"error": "{str(e)}"}}'}

    return EventSourceResponse(proxy_stream())
