"""Routing functions for the LangGraph conditional edges."""
from __future__ import annotations

from synapse_agents.graph.state import AgentState


def route_supervisor(state: AgentState) -> str:
    """Route from supervisor to the chosen agent or END."""
    return state.get("next_agent", "researcher")


def route_critic(state: AgentState) -> str:
    """Route from critic — either end or back to synthesizer for revision."""
    next_agent = state.get("next_agent", "END")
    return next_agent if next_agent in ("synthesizer", "END") else "END"
