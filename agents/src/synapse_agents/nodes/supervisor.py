"""Supervisor node — decides which agent to call next using structured LLM output."""
from __future__ import annotations

from typing import Literal

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel

from synapse_agents.config import settings
from synapse_agents.graph.state import AgentState

logger = structlog.get_logger(__name__)

MEMBERS = ["researcher", "analyst", "synthesizer"]
OPTIONS = MEMBERS + ["END"]


class SupervisorDecision(BaseModel):
    next_agent: Literal["researcher", "analyst", "synthesizer", "END"]
    reasoning: str


SYSTEM_PROMPT = """You are the orchestration supervisor for a multi-agent research platform.
Your job is to route the research task to the right specialist agent based on what's been done.

Available agents:
- **researcher**: Gathers information via news search, ArXiv papers, web scraping, knowledge base
- **analyst**: Performs quantitative analysis and data interpretation
- **synthesizer**: Writes the final structured intelligence report (call ONLY when research is complete)

Routing rules:
1. Start with researcher to gather information
2. Call analyst if the query requires quantitative analysis or data interpretation
3. Call synthesizer when you have enough information for a comprehensive report
4. Choose END only after synthesizer has produced the final report
5. Avoid calling the same agent more than twice in a row
6. Respect the iteration limit — synthesize by iteration 10

Always include clear reasoning for your decision."""


def _get_llm() -> ChatAnthropic:
    return ChatAnthropic(
        model=settings.llm_model,
        api_key=settings.anthropic_api_key,
        temperature=0,
    )


async def supervisor_node(
    state: AgentState, config: RunnableConfig
) -> dict:
    """Route to the next agent or end the pipeline."""
    logger.info(
        "supervisor",
        iteration=state["iteration_count"],
        research_count=len(state.get("research_results", [])),
        has_analysis=bool(state.get("analysis_results")),
        has_report=bool(state.get("final_report")),
    )

    llm = _get_llm()
    structured_llm = llm.with_structured_output(SupervisorDecision)

    context_summary = _build_context_summary(state)

    messages = [
        SystemMessage(
            content=(
                f"{SYSTEM_PROMPT}\n\n"
                f"Current state:\n{context_summary}\n\n"
                f"Iterations used: {state['iteration_count']} / "
                f"{settings.agent_max_iterations}\n"
                f"Decide what to do next."
            )
        ),
        *state["messages"][-6:],
    ]

    decision: SupervisorDecision = await structured_llm.ainvoke(messages, config=config)

    # Safety: force synthesizer if approaching iteration limit
    if state["iteration_count"] >= settings.agent_max_iterations - 2:
        if decision.next_agent not in ("synthesizer", "END"):
            decision.next_agent = "synthesizer"
            decision.reasoning = "Approaching iteration limit — forcing synthesis."

    logger.info(
        "supervisor_decision",
        next_agent=decision.next_agent,
        reasoning=decision.reasoning[:100],
    )

    return {
        "next_agent": decision.next_agent,
        "supervisor_reasoning": decision.reasoning,
        "iteration_count": state["iteration_count"] + 1,
    }


def _build_context_summary(state: AgentState) -> str:
    parts = [f"Query: {state['query']}"]
    if state.get("research_results"):
        parts.append(f"Research gathered: {len(state['research_results'])} result(s)")
    if state.get("analysis_results"):
        parts.append(f"Analysis done: {len(state['analysis_results'])} result(s)")
    if state.get("final_report"):
        parts.append("Final report: READY")
    if state.get("critic_feedback"):
        parts.append(f"Critic feedback: {state['critic_feedback'][:150]}")
    return "\n".join(parts)
