"""Shared pytest fixtures for agent service tests."""
from __future__ import annotations

import pytest
import fakeredis.aioredis


@pytest.fixture
async def fake_redis():
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield client
    await client.aclose()
