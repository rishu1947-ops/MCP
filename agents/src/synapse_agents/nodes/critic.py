"""Critic node — evaluates the synthesized report and decides to approve or revise."""
from __future__ import annotations

from typing import Literal

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel

from synapse_agents.config import settings
from synapse_agents.graph.state import AgentState

logger = structlog.get_logger(__name__)


class CriticDecision(BaseModel):
    verdict: Literal["approve", "revise"]
    feedback: str
    quality_score: int  # 1-10


CRITIC_PROMPT = """You are a quality control agent reviewing an intelligence report.

Evaluate the report against these criteria (score 1-10 each):
1. **Completeness**: Does it fully answer the query?
2. **Evidence**: Are claims backed by specific research findings?
3. **Structure**: Does it follow the required format with all sections?
4. **Accuracy**: No hallucinated facts or internal contradictions?
5. **Actionability**: Are conclusions useful and specific?

Decision rules:
- Score ≥ 7 on all criteria → approve
- Any score < 6 → revise (provide specific, actionable feedback)
- If this is a revision (critic_feedback was already applied) → approve unless critically flawed
- Maximum 1 revision cycle to avoid infinite loops

Your feedback must be specific: tell the synthesizer exactly what to fix."""


def _get_llm() -> ChatAnthropic:
    return ChatAnthropic(
        model=settings.llm_model,
        api_key=settings.anthropic_api_key,
        temperature=0,
    )


async def critic_node(
    state: AgentState, config: RunnableConfig
) -> dict:
    """Evaluate the report and decide: approve or send back for revision."""
    logger.info("critic_starting")

    # Only allow one revision cycle
    if state.get("critic_feedback"):
        logger.info("critic_auto_approve", reason="Already revised once")
        return {
            "next_agent": "END",
            "messages": [AIMessage(content="Report approved after revision.")],
        }

    llm = _get_llm()
    structured_llm = llm.with_structured_output(CriticDecision)

    messages = [
        SystemMessage(content=CRITIC_PROMPT),
        HumanMessage(
            content=(
                f"Original query: {state['query']}\n\n"
                f"Report to evaluate:\n{state.get('final_report', '')}"
            )
        ),
    ]

    decision: CriticDecision = await structured_llm.ainvoke(messages, config=config)

    logger.info(
        "critic_decision",
        verdict=decision.verdict,
        score=decision.quality_score,
        feedback=decision.feedback[:100],
    )

    if decision.verdict == "approve":
        return {
            "next_agent": "END",
            "messages": [
                AIMessage(content=f"Report approved. Quality score: {decision.quality_score}/10")
            ],
        }
    else:
        return {
            "next_agent": "synthesizer",  # send back for revision
            "critic_feedback": decision.feedback,
            "final_report": None,  # clear so synthesizer re-writes
            "messages": [
                AIMessage(
                    content=f"Revision requested (score: {decision.quality_score}/10): {decision.feedback}"
                )
            ],
        }
