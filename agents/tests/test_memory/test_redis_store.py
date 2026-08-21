"""Tests for RedisMemoryStore — sliding window session memory."""
from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from synapse_agents.memory.redis_store import RedisMemoryStore


@pytest.mark.asyncio
async def test_add_and_get_messages(fake_redis) -> None:
    store = RedisMemoryStore(fake_redis)
    session_id = "test-session-1"

    messages = [HumanMessage(content="Hello"), AIMessage(content="Hi there")]
    await store.add_messages(session_id, messages)

    retrieved = await store.get_messages(session_id)
    assert len(retrieved) == 2
    assert retrieved[0].content == "Hello"
    assert retrieved[1].content == "Hi there"


@pytest.mark.asyncio
async def test_empty_session_returns_empty_list(fake_redis) -> None:
    store = RedisMemoryStore(fake_redis)
    retrieved = await store.get_messages("nonexistent-session")
    assert retrieved == []


@pytest.mark.asyncio
async def test_sliding_window_trims_old_messages(fake_redis) -> None:
    store = RedisMemoryStore(fake_redis)
    store._window = 3  # override for test
    session_id = "test-session-window"

    for i in range(5):
        await store.add_messages(session_id, [HumanMessage(content=f"msg-{i}")])

    retrieved = await store.get_messages(session_id)
    assert len(retrieved) == 3
    # Should keep the most recent 3
    assert retrieved[-1].content == "msg-4"


@pytest.mark.asyncio
async def test_clear_session(fake_redis) -> None:
    store = RedisMemoryStore(fake_redis)
    session_id = "test-session-clear"

    await store.add_messages(session_id, [HumanMessage(content="test")])
    assert len(await store.get_messages(session_id)) == 1

    await store.clear_session(session_id)
    assert await store.get_messages(session_id) == []


@pytest.mark.asyncio
async def test_sessions_are_isolated(fake_redis) -> None:
    store = RedisMemoryStore(fake_redis)

    await store.add_messages("session-a", [HumanMessage(content="A's message")])
    await store.add_messages("session-b", [HumanMessage(content="B's message")])

    a_messages = await store.get_messages("session-a")
    b_messages = await store.get_messages("session-b")

    assert a_messages[0].content == "A's message"
    assert b_messages[0].content == "B's message"
