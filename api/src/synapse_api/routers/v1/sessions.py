"""Session management router — clear conversation memory."""
from __future__ import annotations

import redis.asyncio as aioredis
import structlog
from fastapi import APIRouter, Depends, HTTPException

from synapse_api.dependencies import get_redis

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/v1/sessions", tags=["sessions"])


@router.delete("/{session_id}")
async def clear_session(
    session_id: str,
    redis_client: aioredis.Redis = Depends(get_redis),
) -> dict:
    """Clear conversation memory for a session (does not affect semantic cache)."""
    try:
        key = f"memory:{session_id}:messages"
        deleted = await redis_client.delete(key)
        logger.info("session_cleared", session_id=session_id, existed=bool(deleted))
        return {"session_id": session_id, "cleared": bool(deleted)}
    except Exception as e:
        logger.error("session_clear_failed", session_id=session_id, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to clear session") from e
