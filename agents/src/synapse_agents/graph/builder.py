"""
LangGraph graph construction.

Graph topology (ADR-005):
  START → supervisor
  supervisor → researcher | analyst | synthesizer | END
  researcher → supervisor
  analyst    → supervisor
  synthesizer → critic
  critic → synthesizer (revision) | END
"""
from __future__ import annotations

from functools import partial

import structlog
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph

from synapse_agents.graph.router import route_critic, route_supervisor
from synapse_agents.graph.state import AgentState
from synapse_agents.nodes.analyst import analyst_node
from synapse_agents.nodes.critic import critic_node
from synapse_agents.nodes.researcher import researcher_node
from synapse_agents.nodes.supervisor import supervisor_node
from synapse_agents.nodes.synthesizer import synthesizer_node

logger = structlog.get_logger(__name__)


def build_graph(tools: list[BaseTool]) -> StateGraph:
    """
    Build and compile the multi-agent LangGraph.

    Tools are injected at build time so nodes receive them via closure —
    the graph itself remains stateless and reusable.
    """
    graph = StateGraph(AgentState)

    # Bind tools to nodes that need them
    researcher = partial(researcher_node, tools=tools)
    analyst = partial(analyst_node, tools=tools)

    # Add nodes
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("researcher", researcher)
    graph.add_node("analyst", analyst)
    graph.add_node("synthesizer", synthesizer_node)
    graph.add_node("critic", critic_node)

    # Entry point
    graph.add_edge(START, "supervisor")

    # Supervisor conditionally routes to agents or END
    graph.add_conditional_edges(
        "supervisor",
        route_supervisor,
        {
            "researcher": "researcher",
            "analyst": "analyst",
            "synthesizer": "synthesizer",
            "END": END,
        },
    )

    # Agents always return to supervisor
    graph.add_edge("researcher", "supervisor")
    graph.add_edge("analyst", "supervisor")

    # Synthesizer always goes to critic
    graph.add_edge("synthesizer", "critic")

    # Critic approves (END) or requests revision (back to synthesizer)
    graph.add_conditional_edges(
        "critic",
        route_critic,
        {
            "synthesizer": "synthesizer",
            "END": END,
        },
    )

    compiled = graph.compile()
    logger.info("graph_compiled", tools=[t.name for t in tools])
    return compiled


def get_initial_state(query: str, session_id: str, max_sources: int = 10) -> AgentState:
    """Construct a clean initial state for a new agent run."""
    from langchain_core.messages import HumanMessage
    return AgentState(
        messages=[HumanMessage(content=query)],
        query=query,
        session_id=session_id,
        max_sources=max_sources,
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
