"""Shared pytest fixtures for MCP server tests."""
from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from synapse_mcp.server import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
