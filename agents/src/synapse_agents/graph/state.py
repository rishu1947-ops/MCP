"""LangGraph state schema — the single shared dict flowing through all nodes."""
from __future__ import annotations

import operator
from typing import Annotated

from langchain_core.messages import BaseMessage
from langgraph.graph import MessagesState
from typing_extensions import TypedDict

from synapse_shared.models import Source


class AgentState(TypedDict):
    # LangGraph manages message accumulation with the operator.add reducer
    messages: Annotated[list[BaseMessage], operator.add]

    # Core request fields
    query: str
    session_id: str
    max_sources: int

    # Accumulated research data
    research_results: list[str]       # raw text from researcher agent
    analysis_results: list[str]       # raw text from analyst agent
    sources: list[Source]

    # Final outputs
    final_report: str | None

    # Routing / control
    next_agent: str                   # "researcher" | "analyst" | "synthesizer" | "END"
    supervisor_reasoning: str
    critic_feedback: str | None
    iteration_count: int
    cache_hit: bool
