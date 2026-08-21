"""API response schemas."""
from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    agent_service: bool
    redis: bool


class StatsResponse(BaseModel):
    semantic_cache: dict
    rate_limit_per_minute: int
