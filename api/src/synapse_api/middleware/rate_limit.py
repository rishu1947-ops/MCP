"""Redis-backed sliding-window rate limiter."""
from __future__ import annotations

import time

import redis.asyncio as aioredis
import structlog
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from synapse_api.config import settings

logger = structlog.get_logger(__name__)

EXEMPT_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, redis_client: aioredis.Redis) -> None:
        super().__init__(app)
        self._redis = redis_client
        self._limit = settings.rate_limit_requests_per_minute
        self._window = 60  # seconds

    async def dispatch(self, request: Request, call_next):
        if request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        client_id = request.headers.get("X-API-Key", request.client.host if request.client else "anon")
        key = f"ratelimit:{client_id}:{int(time.time() // self._window)}"

        try:
            count = await self._redis.incr(key)
            if count == 1:
                await self._redis.expire(key, self._window)

            if count > self._limit:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": f"Rate limit exceeded: {self._limit} requests per minute"
                    },
                    headers={"Retry-After": str(self._window)},
                )
        except Exception as e:
            # Fail open — don't block requests if Redis is down
            logger.warning("rate_limit_check_failed", error=str(e))

        return await call_next(request)
