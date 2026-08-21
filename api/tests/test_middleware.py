"""Tests for auth and rate-limit middleware."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from synapse_api.config import settings


@pytest.mark.asyncio
async def test_health_endpoint_no_auth_required(async_client) -> None:
    response = await async_client.get("/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_protected_endpoint_rejects_missing_key(async_client) -> None:
    response = await async_client.post(
        "/v1/intelligence/query", json={"query": "test query here"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_rejects_wrong_key(async_client) -> None:
    response = await async_client.post(
        "/v1/intelligence/query",
        json={"query": "test query here"},
        headers={"X-API-Key": "wrong-key"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_request_id_header_added(async_client) -> None:
    response = await async_client.get("/health")
    assert "X-Request-ID" in response.headers


@pytest.mark.asyncio
async def test_request_id_preserved_if_provided(async_client) -> None:
    response = await async_client.get(
        "/health", headers={"X-Request-ID": "custom-trace-id-123"}
    )
    assert response.headers["X-Request-ID"] == "custom-trace-id-123"
