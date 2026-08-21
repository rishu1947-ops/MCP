"""Analyst node — interprets research findings and performs data analysis."""
from __future__ import annotations

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool

from synapse_agents.config import settings
from synapse_agents.graph.state import AgentState

logger = structlog.get_logger(__name__)

ANALYST_PROMPT = """You are a specialist data analyst agent.
Your role: interpret quantitative information, identify patterns, and provide analytical insights.

Available tools:
- analyze_data: Statistical analysis and anomaly detection (use when structured data is present)
- scrape_url: Fetch specific URLs containing data tables or reports

Instructions:
1. Review the research findings from the researcher
2. If structured/numerical data is present, use analyze_data
3. Identify key trends, patterns, anomalies, or insights
4. Provide concise analytical conclusions the synthesizer can use
5. Flag data quality issues or conflicting signals

Be precise and quantitative where possible."""


def _get_llm_with_tools(tools: list[BaseTool]) -> ChatAnthropic:
    llm = ChatAnthropic(
        model=settings.llm_model,
        api_key=settings.anthropic_api_key,
        temperature=0,
    )
    analysis_tools = [t for t in tools if t.name in ("analyze_data", "scrape_url")]
    return llm.bind_tools(analysis_tools) if analysis_tools else llm


async def analyst_node(
    state: AgentState,
    tools: list[BaseTool],
    config: RunnableConfig,
) -> dict:
    """Run the analyst agent — interprets findings and runs data analysis."""
    logger.info("analyst_starting", query=state["query"][:60])

    llm_with_tools = _get_llm_with_tools(tools)

    research_context = "\n\n".join(state.get("research_results", []))[:4000]

    messages = [
        SystemMessage(content=ANALYST_PROMPT),
        HumanMessage(
            content=(
                f"Query: {state['query']}\n\n"
                f"Research gathered so far:\n{research_context}\n\n"
                "Provide analytical insights. Use analyze_data if any numerical data is present."
            )
        ),
    ]

    collected_analysis: list[str] = []
    max_tool_calls = 3
    tool_call_count = 0

    response = await llm_with_tools.ainvoke(messages, config=config)

    while response.tool_calls and tool_call_count < max_tool_calls:
        tool_call_count += 1
        messages.append(response)

        for tool_call in response.tool_calls:
            tool = next((t for t in tools if t.name == tool_call["name"]), None)
            if tool is None:
                continue

            tool_args = tool_call.get("args", {})
            logger.info("analyst_tool_call", tool=tool_call["name"])

            result = await tool.ainvoke(tool_args, config=config)
            result_str = str(result)
            collected_analysis.append(f"[{tool_call['name']}]: {result_str}")

            from langchain_core.messages import ToolMessage
            messages.append(ToolMessage(
                content=result_str[:2000],
                tool_call_id=tool_call["id"],
            ))

        response = await llm_with_tools.ainvoke(messages, config=config)

    final_content = response.content if isinstance(response.content, str) else str(response.content)
    logger.info("analyst_done", tool_calls=tool_call_count)

    return {
        "analysis_results": state.get("analysis_results", []) + collected_analysis + [final_content],
        "messages": [AIMessage(content=f"Analyst insights:\n{final_content}")],
    }
