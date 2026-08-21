"""Tests for the MCP server health endpoint and tool registration.

Verified against the real `mcp` SDK (v2.0's high-level MCPServer API,
using @server.tool() decorators with auto-derived schemas — NOT the
older low-level Server.list_tools()/call_tool() decorator pattern).
"""
from __future__ import annotations

import pytest

from synapse_mcp.server import REGISTERED_TOOL_NAMES, server


def test_health_endpoint(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "synapse-mcp"
    assert data["tools"] == len(REGISTERED_TOOL_NAMES)


@pytest.mark.asyncio
async def test_all_expected_tools_registered() -> None:
    tools = await server.list_tools()
    tool_names = {t.name for t in tools}
    expected = {
        "search_arxiv",
        "search_news",
        "scrape_url",
        "query_knowledge_base",
        "analyze_data",
    }
    assert expected.issubset(tool_names)


@pytest.mark.asyncio
async def test_tools_have_valid_schemas() -> None:
    tools = await server.list_tools()
    for tool in tools:
        assert tool.name
        assert tool.description
        assert "properties" in tool.input_schema
        assert "required" in tool.input_schema


@pytest.mark.asyncio
async def test_unknown_tool_raises_tool_error() -> None:
    from mcp.server.mcpserver.exceptions import ToolError

    with pytest.raises(ToolError):
        await server.call_tool("nonexistent_tool", {})
