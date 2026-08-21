"""Redis-backed sliding-window working memory for agent sessions."""
from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis
import structlog
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage

from synapse_agents.config import settings
from synapse_shared.exceptions import CacheError

logger = structlog.get_logger(__name__)

MSG_TYPE_MAP = {
    "human": HumanMessage,
    "ai": AIMessage,
    "system": SystemMessage,
}


def _serialize_message(msg: BaseMessage) -> str:
    return json.dumps({"type": msg.type, "content": msg.content})


def _deserialize_message(raw: str) -> BaseMessage:
    data = json.loads(raw)
    cls = MSG_TYPE_MAP.get(data["type"], HumanMessage)
    return cls(content=data["content"])


class RedisMemoryStore:
    """
    Sliding-window conversation memory stored in Redis.
    Each session maintains a capped list of serialized messages.
    """

    def __init__(self, redis_client: aioredis.Redis) -> None:
        self._redis = redis_client
        self._window = settings.agent_memory_window
        self._ttl = settings.agent_memory_ttl_seconds

    def _key(self, session_id: str) -> str:
        return f"memory:{session_id}:messages"

    async def get_messages(self, session_id: str) -> list[BaseMessage]:
        try:
            key = self._key(session_id)
            raw_messages = await self._redis.lrange(key, 0, -1)
            return [_deserialize_message(r) for r in raw_messages]
        except Exception as e:
            logger.warning("redis_memory_read_failed", session_id=session_id, error=str(e))
            return []

    async def add_messages(self, session_id: str, messages: list[BaseMessage]) -> None:
        try:
            key = self._key(session_id)
            pipe = self._redis.pipeline()
            for msg in messages:
                pipe.rpush(key, _serialize_message(msg))
            # Trim to sliding window
            pipe.ltrim(key, -self._window, -1)
            pipe.expire(key, self._ttl)
            await pipe.execute()
        except Exception as e:
            logger.warning("redis_memory_write_failed", session_id=session_id, error=str(e))

    async def clear_session(self, session_id: str) -> None:
        try:
            await self._redis.delete(self._key(session_id))
        except Exception as e:
            logger.warning("redis_memory_clear_failed", session_id=session_id, error=str(e))
