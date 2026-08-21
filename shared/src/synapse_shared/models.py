"""Shared Pydantic models used across all Synapse services."""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EventType(str, Enum):
    THINKING = "thinking"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    AGENT_HANDOFF = "agent_handoff"
    RESPONSE = "response"
    ERROR = "error"
    DONE = "done"


class AgentEvent(BaseModel):
    event_type: EventType
    content: Any
    agent: str | None = None
    tool_name: str | None = None
    session_id: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class Source(BaseModel):
    title: str
    url: str | None = None
    source_type: str  # "arxiv" | "news" | "web" | "knowledge_base"
    published_at: str | None = None
    relevance_score: float | None = None


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=5, max_length=2000, description="Research query")
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    max_sources: int = Field(default=10, ge=1, le=50)


class AgentRunRequest(BaseModel):
    """Sent from API → Agent service."""
    query: str
    session_id: str
    max_sources: int = 10


class IntelligenceReport(BaseModel):
    session_id: str
    report: str
    sources: list[Source] = []
    latency_ms: float
    cache_hit: bool = False
    token_usage: dict[str, int] = {}
    agent_iterations: int = 0
