"""Shared exception hierarchy — import in any service to raise/catch."""
from __future__ import annotations


class SynapseError(Exception):
    """Base for all Synapse application errors."""
    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


class MCPToolError(SynapseError):
    """A tool call to the MCP server failed."""


class AgentTimeoutError(SynapseError):
    """Agent run exceeded max allowed time."""


class CacheError(SynapseError):
    """Redis cache read/write failure — non-fatal, should be caught and ignored."""


class KnowledgeBaseError(SynapseError):
    """ChromaDB query or upsert failed."""


class RateLimitError(SynapseError):
    """Client exceeded rate limit."""
    status_code: int = 429


class AuthError(SynapseError):
    """Invalid or missing API key."""
    status_code: int = 401
