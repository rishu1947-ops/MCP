"""
Synapse API Gateway — FastAPI entrypoint.

Responsibilities:
  - Auth (X-API-Key)
  - Rate limiting (Redis sliding window)
  - Request ID tracing
  - Proxy queries to agent service, streaming SSE
  - Health + stats aggregation
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import redis.asyncio as aioredis
import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from synapse_api.config import settings
from synapse_api.dependencies import close_dependencies, get_redis
from synapse_api.middleware.auth import APIKeyMiddleware
from synapse_api.middleware.rate_limit import RateLimitMiddleware
from synapse_api.middleware.request_id import RequestIDMiddleware
from synapse_api.routers.v1 import health, intelligence, sessions
from synapse_shared.logging import setup_logging

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging(level=settings.log_level, fmt=settings.log_format)
    logger.info("api_gateway_started", agent_service=settings.agent_service_url)
    yield
    await close_dependencies()
    logger.info("api_gateway_stopped")


app = FastAPI(
    title="Synapse API Gateway",
    description="Production gateway for the Synapse multi-agent intelligence platform",
    version="0.1.0",
    lifespan=lifespan,
)

# ── Middleware (order matters — outermost first) ────────────────────────────────
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(RequestIDMiddleware)
app.add_middleware(RateLimitMiddleware, redis_client=get_redis())
app.add_middleware(APIKeyMiddleware)

# ── Routers ──────────────────────────────────────────────────────────────────
app.include_router(health.router)
app.include_router(intelligence.router)
app.include_router(sessions.router)


if __name__ == "__main__":
    uvicorn.run(
        "synapse_api.main:app",
        host=settings.host,
        port=settings.port,
        log_config=None,
    )
