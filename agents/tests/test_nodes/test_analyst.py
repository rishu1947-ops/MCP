"""Tests for the analyst node — including its tool-scoping behavior."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel

from synapse_agents.graph.state import AgentState
from synapse_agents.nodes.analyst import analyst_node


def _base_state(**overrides) -> AgentState:
    state = AgentState(
        messages=[HumanMessage(content="test query")],
        query="test query",
        session_id="test-session",
        max_sources=10,
        research_results=["some prior research finding"],
        analysis_results=[],
        sources=[],
        final_report=None,
        next_agent="analyst",
        supervisor_reasoning="",
        critic_feedback=None,
        iteration_count=0,
        cache_hit=False,
    )
    state.update(overrides)
    return state


class _EmptyInput(BaseModel):
    pass


class _FakeTool(BaseTool):
    name: str
    description: str = "fake tool"
    args_schema: type[BaseModel] = _EmptyInput

    def _run(self) -> str:
        return "fake result"

    async def _arun(self) -> str:
        return "fake result"


@pytest.mark.asyncio
async def test_analyst_only_binds_analysis_relevant_tools() -> None:
    """
    The analyst must only receive analyze_data and scrape_url — not the
    full research toolset (search_arxiv, search_news, query_knowledge_base).
    This keeps its role scoped: it shouldn't be able to launch new searches,
    only interpret what the researcher already gathered.
    """
    all_tools = [
        _FakeTool(name="search_arxiv"),
        _FakeTool(name="search_news"),
        _FakeTool(name="scrape_url"),
        _FakeTool(name="query_knowledge_base"),
        _FakeTool(name="analyze_data"),
    ]

    captured = {}

    def fake_bind_tools(tools):
        captured["tools"] = tools
        mock = MagicMock()
        mock.ainvoke = AsyncMock(return_value=AIMessage(content="analysis complete", tool_calls=[]))
        return mock

    with patch("synapse_agents.nodes.analyst.ChatAnthropic") as MockLLM:
        instance = MagicMock()
        instance.bind_tools = MagicMock(side_effect=fake_bind_tools)
        MockLLM.return_value = instance

        await analyst_node(_base_state(), tools=all_tools, config={})

    bound_names = {t.name for t in captured["tools"]}
    assert bound_names == {"analyze_data", "scrape_url"}


@pytest.mark.asyncio
async def test_analyst_appends_findings_to_analysis_results() -> None:
    all_tools = [_FakeTool(name="analyze_data"), _FakeTool(name="scrape_url")]

    with patch("synapse_agents.nodes.analyst.ChatAnthropic") as MockLLM:
        instance = MagicMock()
        bound = MagicMock()
        bound.ainvoke = AsyncMock(
            return_value=AIMessage(content="Revenue trend is increasing 12% QoQ.", tool_calls=[])
        )
        instance.bind_tools = MagicMock(return_value=bound)
        MockLLM.return_value = instance

        result = await analyst_node(_base_state(), tools=all_tools, config={})

    assert any("Revenue trend is increasing" in r for r in result["analysis_results"])
    assert "Revenue trend is increasing" in result["messages"][0].content


@pytest.mark.asyncio
async def test_analyst_handles_no_analyzable_tools_gracefully() -> None:
    """If neither analyze_data nor scrape_url is in the tool list, the LLM
    should still be called (without tool binding) rather than crashing."""
    unrelated_tools = [_FakeTool(name="search_arxiv"), _FakeTool(name="search_news")]

    with patch("synapse_agents.nodes.analyst.ChatAnthropic") as MockLLM:
        instance = MagicMock()
        instance.ainvoke = AsyncMock(
            return_value=AIMessage(content="No quantitative data available.", tool_calls=[])
        )
        MockLLM.return_value = instance

        result = await analyst_node(_base_state(), tools=unrelated_tools, config={})

    assert "No quantitative data available" in result["messages"][0].content
