"""Tests for the researcher node's agentic tool-calling loop."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from synapse_agents.graph.state import AgentState
from synapse_agents.nodes.researcher import researcher_node


def _base_state(**overrides) -> AgentState:
    state = AgentState(
        messages=[HumanMessage(content="test query")],
        query="test query",
        session_id="test-session",
        max_sources=10,
        research_results=[],
        analysis_results=[],
        sources=[],
        final_report=None,
        next_agent="researcher",
        supervisor_reasoning="",
        critic_feedback=None,
        iteration_count=0,
        cache_hit=False,
    )
    state.update(overrides)
    return state


class _SearchInput(BaseModel):
    query: str = Field(...)


class _FakeTool(BaseTool):
    """Minimal real BaseTool — exercises actual LangChain tool invocation,
    not a mock of the tool interface itself."""

    name: str
    description: str = "fake tool for testing"
    args_schema: type[BaseModel] = _SearchInput

    def _run(self, query: str) -> str:
        return f"{self.name} results for {query}"

    async def _arun(self, query: str) -> str:
        return f"{self.name} results for {query}"


def _tool_call_response(tool_name: str, args: dict, call_id: str = "call_1") -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": tool_name, "args": args, "id": call_id}])


def _final_response(content: str) -> AIMessage:
    return AIMessage(content=content, tool_calls=[])


@pytest.mark.asyncio
async def test_researcher_executes_one_tool_call_then_synthesizes() -> None:
    tools = [_FakeTool(name="search_arxiv"), _FakeTool(name="search_news")]

    responses = [
        _tool_call_response("search_arxiv", {"query": "MCP protocol"}),
        _final_response("Found relevant papers on MCP."),
    ]
    call_count = {"n": 0}

    async def fake_ainvoke(messages, config=None):
        resp = responses[call_count["n"]]
        call_count["n"] += 1
        return resp

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(side_effect=fake_ainvoke)

    with patch("synapse_agents.nodes.researcher._get_llm_with_tools", return_value=mock_llm):
        result = await researcher_node(_base_state(), tools=tools, config={})

    assert len(result["research_results"]) == 1
    assert "search_arxiv" in result["research_results"][0]
    assert "MCP protocol" in result["research_results"][0]
    assert "Found relevant papers" in result["messages"][0].content


@pytest.mark.asyncio
async def test_researcher_caps_at_max_tool_calls() -> None:
    """Prevents runaway cost/latency if the LLM keeps requesting tools indefinitely."""
    tools = [_FakeTool(name="search_arxiv")]

    # Far more tool-call responses than the hardcoded max_tool_calls=6 in the source
    responses = [
        _tool_call_response("search_arxiv", {"query": f"q{i}"}, call_id=f"call_{i}")
        for i in range(20)
    ]
    call_count = {"n": 0}

    async def fake_ainvoke(messages, config=None):
        resp = responses[call_count["n"]]
        call_count["n"] += 1
        return resp

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(side_effect=fake_ainvoke)

    with patch("synapse_agents.nodes.researcher._get_llm_with_tools", return_value=mock_llm):
        result = await researcher_node(_base_state(), tools=tools, config={})

    assert len(result["research_results"]) == 6, "must stop at max_tool_calls=6 regardless of LLM behavior"


@pytest.mark.asyncio
async def test_researcher_handles_zero_tool_calls() -> None:
    """If the LLM answers directly without calling any tool, the node must not crash."""
    tools = [_FakeTool(name="search_arxiv")]

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=_final_response("No research needed for this query."))

    with patch("synapse_agents.nodes.researcher._get_llm_with_tools", return_value=mock_llm):
        result = await researcher_node(_base_state(), tools=tools, config={})

    assert result["research_results"] == []
    assert "No research needed" in result["messages"][0].content
