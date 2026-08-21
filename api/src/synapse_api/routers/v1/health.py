"""Health check router."""
from __future__ import annotations

import httpx
import redis.asyncio as aioredis
import structlog
from fastapi import APIRouter, Depends

from synapse_api.config import settings
from synapse_api.dependencies import get_http_client, get_redis
from synapse_api.schemas.responses import HealthResponse, StatsResponse

logger = structlog.get_logger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(
    redis_client: aioredis.Redis = Depends(get_redis),
    http_client: httpx.AsyncClient = Depends(get_http_client),
) -> HealthResponse:
    redis_ok = False
    try:
        await redis_client.ping()
        redis_ok = True
    except Exception as e:
        logger.warning("redis_health_check_failed", error=str(e))

    agent_ok = False
    try:
        resp = await http_client.get("/health", timeout=5.0)
        agent_ok = resp.status_code == 200
    except Exception as e:
        logger.warning("agent_health_check_failed", error=str(e))

    status = "ok" if (redis_ok and agent_ok) else "degraded"
    return HealthResponse(status=status, agent_service=agent_ok, redis=redis_ok)


@router.get("/stats", response_model=StatsResponse)
async def stats(http_client: httpx.AsyncClient = Depends(get_http_client)) -> StatsResponse:
    cache_stats = {}
    try:
        resp = await http_client.get("/stats", timeout=5.0)
        if resp.status_code == 200:
            cache_stats = resp.json().get("semantic_cache", {})
    except Exception as e:
        logger.warning("stats_fetch_failed", error=str(e))

    return StatsResponse(
        semantic_cache=cache_stats,
        rate_limit_per_minute=settings.rate_limit_requests_per_minute,
    )
