"""Tests for SemanticCache — embedding-based similarity lookup."""
from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pytest

from synapse_agents.memory.semantic_cache import SemanticCache, _cosine_similarity


def test_cosine_similarity_identical_vectors() -> None:
    v = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    assert _cosine_similarity(v, v) == pytest.approx(1.0)


def test_cosine_similarity_orthogonal_vectors() -> None:
    a = np.array([1.0, 0.0], dtype=np.float32)
    b = np.array([0.0, 1.0], dtype=np.float32)
    assert _cosine_similarity(a, b) == pytest.approx(0.0)


@pytest.mark.asyncio
async def test_cache_miss_on_empty_cache(fake_redis) -> None:
    cache = SemanticCache(fake_redis)
    with patch("synapse_agents.memory.semantic_cache._embed") as mock_embed:
        mock_embed.return_value = np.array([1.0, 0.0], dtype=np.float32)
        result = await cache.get("some query")
        assert result is None


@pytest.mark.asyncio
async def test_cache_hit_on_identical_query(fake_redis) -> None:
    cache = SemanticCache(fake_redis)
    fixed_embedding = np.array([1.0, 0.0, 0.0], dtype=np.float32)

    with patch("synapse_agents.memory.semantic_cache._embed", return_value=fixed_embedding):
        await cache.set("What is MCP?", "MCP is a protocol...")
        result = await cache.get("What is MCP?")
        assert result == "MCP is a protocol..."


@pytest.mark.asyncio
async def test_cache_miss_below_threshold(fake_redis) -> None:
    cache = SemanticCache(fake_redis)
    cache._threshold = 0.95

    emb_a = np.array([1.0, 0.0], dtype=np.float32)
    emb_b = np.array([0.5, 0.866], dtype=np.float32)  # ~60 degrees apart, similarity ~0.5

    with patch("synapse_agents.memory.semantic_cache._embed", side_effect=[emb_a, emb_b]):
        await cache.set("first query", "first response")

    with patch("synapse_agents.memory.semantic_cache._embed", return_value=emb_b):
        result = await cache.get("very different query")
        assert result is None


@pytest.mark.asyncio
async def test_stats_tracks_hits_and_misses(fake_redis) -> None:
    cache = SemanticCache(fake_redis)
    fixed_embedding = np.array([1.0, 0.0], dtype=np.float32)

    with patch("synapse_agents.memory.semantic_cache._embed", return_value=fixed_embedding):
        await cache.get("miss query")           # miss (empty cache)
        await cache.set("cached query", "resp")
        await cache.get("cached query")          # hit

    stats = await cache.get_stats()
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["total_queries"] == 2
    assert stats["hit_rate_pct"] == 50.0


@pytest.mark.asyncio
async def test_cache_get_never_raises_on_redis_failure() -> None:
    """Cache failures must be non-fatal — the agent pipeline should continue."""
    class BrokenRedis:
        async def hgetall(self, *a, **kw):
            raise ConnectionError("redis down")

    cache = SemanticCache(BrokenRedis())
    result = await cache.get("any query")
    assert result is None  # fails gracefully, doesn't raise
