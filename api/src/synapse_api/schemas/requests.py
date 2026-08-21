"""API request schemas."""
from __future__ import annotations

from pydantic import BaseModel, Field


class QueryRequestBody(BaseModel):
    query: str = Field(..., min_length=5, max_length=2000, examples=["Latest developments in AI agent orchestration frameworks"])
    session_id: str | None = Field(default=None, description="Omit to start a new session")
    max_sources: int = Field(default=10, ge=1, le=50)
