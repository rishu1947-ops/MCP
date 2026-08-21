"""Researcher node — calls MCP search/retrieval tools to gather information."""
from __future__ import annotations

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool

from synapse_agents.config import settings
from synapse_agents.graph.state import AgentState
from synapse_shared.models import Source

logger = structlog.get_logger(__name__)

RESEARCHER_PROMPT = """You are a specialist research agent with access to multiple information sources.
Your task: gather comprehensive, relevant information to answer the user's query.

Available tools:
- search_arxiv: Find academic papers and research
- search_news: Find recent news and developments  
- query_knowledge_base: Search internal knowledge base
- scrape_url: Read specific URLs in depth

Strategy:
1. Start broad — search news AND arxiv for the same topic
2. If you find a particularly relevant URL, scrape it for depth
3. Search the knowledge base for any domain-specific documents
4. Prioritize recency for news topics, relevance for academic topics
5. Gather 3-5 distinct sources before finishing

Be thorough. The analyst and synthesizer depend on your findings."""


def _get_llm_with_tools(tools: list[BaseTool]) -> ChatAnthropic:
    llm = ChatAnthropic(
        model=settings.llm_model,
        api_key=settings.anthropic_api_key,
        temperature=0,
    )
    return llm.bind_tools(tools)


async def researcher_node(
    state: AgentState,
    tools: list[BaseTool],
    config: RunnableConfig,
) -> dict:
    """Run the researcher agent — calls MCP tools to gather information."""
    logger.info("researcher_starting", query=state["query"][:60])

    llm_with_tools = _get_llm_with_tools(tools)

    messages = [
        SystemMessage(content=RESEARCHER_PROMPT),
        HumanMessage(content=f"Research this query thoroughly: {state['query']}"),
        *state["messages"][-4:],
    ]

    # Agentic loop — the researcher can call multiple tools
    collected_results: list[str] = []
    sources: list[Source] = []
    max_tool_calls = 6

    tool_call_count = 0
    response = await llm_with_tools.ainvoke(messages, config=config)

    while response.tool_calls and tool_call_count < max_tool_calls:
        tool_call_count += 1
        messages.append(response)

        # Execute all tool calls in this response
        for tool_call in response.tool_calls:
            tool = next((t for t in tools if t.name == tool_call["name"]), None)
            if tool is None:
                continue

            tool_args = tool_call.get("args", {})
            logger.info("researcher_tool_call", tool=tool_call["name"], args=tool_args)

            result = await tool.ainvoke(tool_args, config=config)
            result_str = str(result)
            collected_results.append(f"[{tool_call['name']}]: {result_str}")

            # Extract sources from results
            if "url" in tool_args:
                sources.append(Source(
                    title=f"Web: {tool_args.get('url', '')[:60]}",
                    url=tool_args.get("url"),
                    source_type="web",
                ))
            elif tool_call["name"] == "search_arxiv":
                sources.append(Source(
                    title=f"ArXiv: {tool_args.get('query', '')}",
                    source_type="arxiv",
                ))
            elif tool_call["name"] == "search_news":
                sources.append(Source(
                    title=f"News: {tool_args.get('query', '')}",
                    source_type="news",
                ))

            from langchain_core.messages import ToolMessage
            messages.append(ToolMessage(
                content=result_str[:2000],
                tool_call_id=tool_call["id"],
            ))

        response = await llm_with_tools.ainvoke(messages, config=config)

    final_content = response.content if isinstance(response.content, str) else str(response.content)
    logger.info(
        "researcher_done",
        tool_calls=tool_call_count,
        results_collected=len(collected_results),
    )

    return {
        "research_results": state.get("research_results", []) + collected_results,
        "sources": state.get("sources", []) + sources,
        "messages": [AIMessage(content=f"Researcher findings:\n{final_content}")],
    }
