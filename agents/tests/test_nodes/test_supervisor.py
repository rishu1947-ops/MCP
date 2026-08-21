"""Tests for the supervisor routing node."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import HumanMessage

from synapse_agents.graph.state import AgentState
from synapse_agents.nodes.supervisor import SupervisorDecision, supervisor_node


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


def _make_mock_llm(decision: SupervisorDecision) -> MagicMock:
    """
    Build a mock matching ChatAnthropic's real shape: with_structured_output()
    is a SYNCHRONOUS method that returns a Runnable whose .ainvoke() is async.
    Wrapping the outer llm in AsyncMock (instead of MagicMock) makes
    with_structured_output itself return a coroutine rather than the
    structured-output runnable, which breaks the subsequent .ainvoke() call —
    that mismatch is a real trap this mock avoids.
    """
    mock_llm = MagicMock()
    mock_structured = MagicMock()
    mock_structured.ainvoke = AsyncMock(return_value=decision)
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured)
    return mock_llm


@pytest.mark.asyncio
async def test_supervisor_routes_to_researcher_first() -> None:
    decision = SupervisorDecision(next_agent="researcher", reasoning="Need to gather info first")

    with patch("synapse_agents.nodes.supervisor._get_llm", return_value=_make_mock_llm(decision)):
        result = await supervisor_node(_base_state(), config={})

        assert result["next_agent"] == "researcher"
        assert result["iteration_count"] == 1


@pytest.mark.asyncio
async def test_supervisor_forces_synthesis_near_iteration_limit() -> None:
    """Safety valve: if approaching max iterations, force synthesizer regardless of LLM choice."""
    decision = SupervisorDecision(next_agent="researcher", reasoning="Want more research")

    with patch("synapse_agents.nodes.supervisor._get_llm", return_value=_make_mock_llm(decision)):
        near_limit_state = _base_state(iteration_count=13)  # settings default max=15
        result = await supervisor_node(near_limit_state, config={})

        assert result["next_agent"] == "synthesizer"


@pytest.mark.asyncio
async def test_supervisor_increments_iteration_count() -> None:
    decision = SupervisorDecision(next_agent="analyst", reasoning="Need analysis")

    with patch("synapse_agents.nodes.supervisor._get_llm", return_value=_make_mock_llm(decision)):
        state = _base_state(iteration_count=3)
        result = await supervisor_node(state, config={})

        assert result["iteration_count"] == 4
