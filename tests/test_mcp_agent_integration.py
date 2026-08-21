"""Integration test: agent service ↔ MCP server connectivity."""
from __future__ import annotations

import os

import httpx
import pytest

MCP_SERVER_URL = os.getenv("MCP_HEALTH_URL", "http://localhost:8001/health")
AGENT_SERVICE_URL = os.getenv("AGENT_HEALTH_URL", "http://localhost:8002/health")

pytestmark = pytest.mark.integration


def _reachable(url: str) -> bool:
    try:
        return httpx.get(url, timeout=3.0).status_code == 200
    except Exception:
        return False


@pytest.mark.skipif(not _reachable(MCP_SERVER_URL), reason="MCP server not running")
def test_mcp_server_health() -> None:
    resp = httpx.get(MCP_SERVER_URL, timeout=5.0)
    data = resp.json()
    assert data["status"] == "ok"
    assert data["tools"] >= 5


@pytest.mark.skipif(not _reachable(AGENT_SERVICE_URL), reason="Agent service not running")
def test_agent_service_health() -> None:
    resp = httpx.get(AGENT_SERVICE_URL, timeout=5.0)
    data = resp.json()
    assert data["status"] in ("ok", "degraded")
    assert "mcp_url" in data
