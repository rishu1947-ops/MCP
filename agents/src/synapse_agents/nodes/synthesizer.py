"""Synthesizer node — produces the final structured intelligence report."""
from __future__ import annotations

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from synapse_agents.config import settings
from synapse_agents.graph.state import AgentState

logger = structlog.get_logger(__name__)

SYNTHESIZER_PROMPT = """You are an expert intelligence analyst producing a final research brief.

Write a comprehensive, well-structured report based on the gathered research and analysis.

Report structure (use exactly these markdown headers):
## Executive Summary
2-3 sentence overview of the key finding.

## Key Findings
Bullet points of the most important discoveries (4-8 points).

## Detailed Analysis
In-depth discussion organized by theme or category.

## Data Insights
Quantitative observations, trends, and anomalies (if applicable).

## Conclusions & Implications
What this means, what to watch for, recommended next steps.

## Sources
Brief note on information sources used.

Requirements:
- Be factual and cite specific findings from the research
- Avoid vague language — every claim should trace back to gathered data
- Highlight conflicting information if present
- Keep the total report under 1200 words"""


def _get_llm() -> ChatAnthropic:
    return ChatAnthropic(
        model=settings.llm_model,
        api_key=settings.anthropic_api_key,
        temperature=0.2,
    )


async def synthesizer_node(
    state: AgentState, config: RunnableConfig
) -> dict:
    """Produce the final structured intelligence report."""
    logger.info("synthesizer_starting", query=state["query"][:60])

    llm = _get_llm()

    research_text = "\n\n".join(state.get("research_results", []))[:5000]
    analysis_text = "\n\n".join(state.get("analysis_results", []))[:2000]
    critic_feedback = state.get("critic_feedback", "")

    revision_note = ""
    if critic_feedback:
        revision_note = f"\n\nIMPORTANT — Critic feedback to address in this revision:\n{critic_feedback}"

    messages = [
        SystemMessage(content=SYNTHESIZER_PROMPT),
        HumanMessage(
            content=(
                f"Query: {state['query']}\n\n"
                f"RESEARCH FINDINGS:\n{research_text}\n\n"
                f"ANALYTICAL INSIGHTS:\n{analysis_text}"
                f"{revision_note}\n\n"
                "Write the final intelligence report now."
            )
        ),
    ]

    response = await llm.ainvoke(messages, config=config)
    report = response.content if isinstance(response.content, str) else str(response.content)

    logger.info("synthesizer_done", report_len=len(report))

    return {
        "final_report": report,
        "messages": [AIMessage(content=report)],
    }
