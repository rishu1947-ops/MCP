"""Tests for the health router."""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_health_returns_status_field(async_client) -> None:
    response = await async_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "redis" in data
    assert "agent_service" in data


@pytest.mark.asyncio
async def test_health_status_is_valid_value(async_client) -> None:
    response = await async_client.get("/health")
    data = response.json()
    assert data["status"] in ("ok", "degraded")
