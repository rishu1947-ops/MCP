"""Shared FastAPI dependencies — Redis client, HTTP client for agent service."""
from __future__ import annotations

import httpx
import redis.asyncio as aioredis

from synapse_api.config import settings

_redis: aioredis.Redis | None = None
_http_client: httpx.AsyncClient | None = None


def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(
            base_url=settings.agent_service_url,
            timeout=settings.agent_request_timeout_seconds,
        )
    return _http_client


async def close_dependencies() -> None:
    global _redis, _http_client
    if _redis:
        await _redis.aclose()
        _redis = None
    if _http_client:
        await _http_client.aclose()
        _http_client = None
