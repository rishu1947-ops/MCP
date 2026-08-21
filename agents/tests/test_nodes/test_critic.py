"""Tests for the critic node — quality control and the revision loop guard."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import HumanMessage

from synapse_agents.graph.state import AgentState
from synapse_agents.nodes.critic import CriticDecision, critic_node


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
        next_agent="synthesizer",
        supervisor_reasoning="",
        critic_feedback=None,
        iteration_count=0,
        cache_hit=False,
    )
    state.update(overrides)
    return state


def _make_mock_llm(decision: CriticDecision) -> MagicMock:
    """with_structured_output() is sync; the returned runnable's ainvoke() is async."""
    mock_llm = MagicMock()
    mock_structured = MagicMock()
    mock_structured.ainvoke = AsyncMock(return_value=decision)
    mock_llm.with_structured_output = MagicMock(return_value=mock_structured)
    return mock_llm


@pytest.mark.asyncio
async def test_critic_approves_good_report() -> None:
    decision = CriticDecision(verdict="approve", feedback="Comprehensive and well-cited", quality_score=9)

    with patch("synapse_agents.nodes.critic._get_llm", return_value=_make_mock_llm(decision)):
        state = _base_state(final_report="A thorough, well-structured report.")
        result = await critic_node(state, config={})

        assert result["next_agent"] == "END"


@pytest.mark.asyncio
async def test_critic_requests_revision_on_weak_report() -> None:
    decision = CriticDecision(verdict="revise", feedback="Missing the Data Insights section", quality_score=4)

    with patch("synapse_agents.nodes.critic._get_llm", return_value=_make_mock_llm(decision)):
        state = _base_state(final_report="A thin, underdeveloped report.")
        result = await critic_node(state, config={})

        assert result["next_agent"] == "synthesizer"
        assert result["critic_feedback"] == "Missing the Data Insights section"
        assert result["final_report"] is None, "report must be cleared so synthesizer re-writes it"


@pytest.mark.asyncio
async def test_critic_auto_approves_after_one_revision_no_llm_call() -> None:
    """
    Infinite-loop guard: once critic_feedback is already set (meaning this is
    a re-check of a revised report), the critic must auto-approve WITHOUT
    calling the LLM again — this bounds the graph to at most one revision cycle.
    """
    state = _base_state(
        final_report="Revised report addressing prior feedback.",
        critic_feedback="Earlier feedback that was already applied",
    )

    # _get_llm is mocked to raise if called at all — this makes the assertion
    # a clean, immediate failure if the guard regresses, instead of a slow/
    # flaky real network call to Anthropic with no valid API key.
    with patch(
        "synapse_agents.nodes.critic._get_llm",
        side_effect=AssertionError("guard failed: _get_llm() should not be called on a re-check"),
    ):
        result = await critic_node(state, config={})

    assert result["next_agent"] == "END"
