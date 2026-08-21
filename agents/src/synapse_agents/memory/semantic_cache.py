"""
Redis-based semantic cache for LLM responses.

Architecture (ADR-003):
  On every query we compute an embedding and scan for a cached response
  with cosine similarity ≥ THRESHOLD. At 0.92 this catches near-duplicate
  queries (paraphrases, minor rewordings) while avoiding false positives.

  Storage layout in Redis:
    cache:entries  → Hash  { cache_key → JSON{embedding, response, metadata} }
    cache:stats    → Hash  { hits, misses, total_queries }
"""
from __future__ import annotations

import hashlib
import json
import time
from functools import lru_cache

import numpy as np
import redis.asyncio as aioredis
import structlog
from sentence_transformers import SentenceTransformer

from synapse_agents.config import settings

logger = structlog.get_logger(__name__)

CACHE_ENTRIES_KEY = "cache:entries"
CACHE_STATS_KEY = "cache:stats"


@lru_cache(maxsize=1)
def _get_embedder() -> SentenceTransformer:
    return SentenceTransformer(settings.embed_model)


def _embed(text: str) -> np.ndarray:
    model = _get_embedder()
    emb = model.encode(text, normalize_embeddings=True)
    return emb.astype(np.float32)


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    # Both normalized → dot product = cosine similarity
    return float(np.dot(a, b))


def _cache_key(query: str) -> str:
    return hashlib.sha256(query.encode()).hexdigest()[:16]


class SemanticCache:
    """
    Semantic similarity cache backed by Redis.
    Avoids re-running expensive LLM pipelines for semantically equivalent queries.
    """

    def __init__(self, redis_client: aioredis.Redis) -> None:
        self._redis = redis_client
        self._threshold = settings.semantic_cache_similarity_threshold
        self._ttl = settings.redis_cache_ttl_seconds

    async def get(self, query: str) -> str | None:
        """Return cached response if a semantically similar query exists."""
        try:
            query_emb = _embed(query)
            entries = await self._redis.hgetall(CACHE_ENTRIES_KEY)

            best_score = 0.0
            best_response: str | None = None

            for _, raw_val in entries.items():
                entry = json.loads(raw_val)
                cached_emb = np.array(entry["embedding"], dtype=np.float32)
                score = _cosine_similarity(query_emb, cached_emb)

                if score > best_score:
                    best_score = score
                    if score >= self._threshold:
                        best_response = entry["response"]

            if best_response is not None:
                logger.info(
                    "semantic_cache_hit",
                    query=query[:60],
                    similarity=f"{best_score:.4f}",
                )
                await self._redis.hincrby(CACHE_STATS_KEY, "hits", 1)
                return best_response

            await self._redis.hincrby(CACHE_STATS_KEY, "misses", 1)
            return None

        except Exception as e:
            logger.warning("semantic_cache_get_failed", error=str(e))
            return None

    async def set(self, query: str, response: str) -> None:
        """Store a query-response pair in the semantic cache."""
        try:
            query_emb = _embed(query)
            key = _cache_key(query)
            entry = {
                "query": query[:200],
                "embedding": query_emb.tolist(),
                "response": response,
                "cached_at": time.time(),
            }
            await self._redis.hset(CACHE_ENTRIES_KEY, key, json.dumps(entry))
            # TTL on the entire hash (refreshed on each write)
            await self._redis.expire(CACHE_ENTRIES_KEY, self._ttl)
            logger.info("semantic_cache_set", query=query[:60], key=key)
        except Exception as e:
            logger.warning("semantic_cache_set_failed", error=str(e))

    async def get_stats(self) -> dict[str, int]:
        """Return hit/miss statistics for the Benchmarks dashboard."""
        try:
            raw = await self._redis.hgetall(CACHE_STATS_KEY)
            total_entries = await self._redis.hlen(CACHE_ENTRIES_KEY)
            # Redis client is configured with decode_responses=True, so keys/values
            # arrive as str, not bytes. Handle both defensively in case the client
            # config ever changes.
            hits = int(raw.get("hits") or raw.get(b"hits", 0) or 0)
            misses = int(raw.get("misses") or raw.get(b"misses", 0) or 0)
            total = hits + misses
            return {
                "hits": hits,
                "misses": misses,
                "total_queries": total,
                "hit_rate_pct": round(hits / total * 100, 1) if total else 0,
                "cached_entries": total_entries,
            }
        except Exception as e:
            logger.warning("semantic_cache_stats_failed", error=str(e))
            return {}
