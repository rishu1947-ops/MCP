"""
MCP client — connects to the Synapse MCP server over SSE transport
and exposes tools as LangChain-compatible BaseTool objects.

Architecture note (ADR-001): We connect via MCP protocol, not direct import.
This means the agent graph has zero knowledge of tool implementation details.
"""
from __future__ import annotations

import time
from typing import Any

import structlog
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from synapse_agents.config import settings
from synapse_agents.observability.langfuse_tracer import trace_mcp_tool_call

logger = structlog.get_logger(__name__)


async def get_mcp_tools(trace_id: str | None = None) -> list[BaseTool]:
    """
    Open an MCP client session, discover tools, and return them as
    LangChain BaseTool objects ready to bind to a LangGraph ToolNode.

    The client is opened fresh per agent run to avoid stale SSE connections.
    For high-throughput scenarios this should be replaced with a connection pool.
    """
    logger.info("mcp_client_connecting", url=settings.mcp_server_url)

    client = MultiServerMCPClient(
        {
            "synapse": {
                "transport": "sse",
                "url": settings.mcp_server_url,
                "headers": {
                    "Host": "localhost:8001",
                },
            }
        }
    )

    tools = await client.get_tools()
    logger.info("mcp_tools_loaded", count=len(tools), names=[t.name for t in tools])

    wrapped = [_wrap_tool(t, trace_id) for t in tools]
    return wrapped

def _wrap_tool(tool: BaseTool, trace_id: str | None) -> BaseTool:
    """Instrument a LangChain tool to emit MCP tool call spans to LangFuse."""

    original_invoke = tool._run
    original_ainvoke = tool._arun

    async def instrumented_arun(*args: Any, **kwargs: Any) -> Any:
        start = time.monotonic()
        result = await original_ainvoke(*args, **kwargs)
        latency_ms = (time.monotonic() - start) * 1000
        trace_mcp_tool_call(
            trace_id=trace_id,
            tool_name=tool.name,
            input_args={"args": args, "kwargs": kwargs},
            result=str(result),
            latency_ms=latency_ms,
        )
        return result

    tool._arun = instrumented_arun
    return tool
