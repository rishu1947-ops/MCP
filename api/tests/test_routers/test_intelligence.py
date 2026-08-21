"""Tests for the intelligence query router."""
from __future__ import annotations

import pytest

VALID_HEADERS = {"X-API-Key": "synapse-dev-key-change-in-prod"}


@pytest.mark.asyncio
async def test_query_rejects_short_query(async_client) -> None:
    response = await async_client.post(
        "/v1/intelligence/query",
        json={"query": "hi"},  # below min_length=5
        headers=VALID_HEADERS,
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_query_rejects_empty_query(async_client) -> None:
    response = await async_client.post(
        "/v1/intelligence/query",
        json={"query": ""},
        headers=VALID_HEADERS,
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_query_accepts_valid_request_shape(async_client) -> None:
    """
    Validates request parsing succeeds (200 to start SSE stream).
    Does not assert on stream content — that requires a live agent service
    and is covered by scripts/smoke_test.py against a running deployment.
    """
    response = await async_client.post(
        "/v1/intelligence/query",
        json={"query": "What is the Model Context Protocol?", "max_sources": 5},
        headers=VALID_HEADERS,
    )
    assert response.status_code == 200
