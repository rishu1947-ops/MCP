"""Tests for LangGraph topology — verifies the graph compiles and wires
together all real node functions correctly (not just that each node
works in isolation)."""
from __future__ import annotations

from synapse_agents.graph.builder import build_graph, get_initial_state

EXPECTED_NODES = {
    "__start__",
    "__end__",
    "supervisor",
    "researcher",
    "analyst",
    "synthesizer",
    "critic",
}


def test_graph_compiles_with_no_tools() -> None:
    """Topology should compile independent of what tools are bound —
    tool binding happens at researcher/analyst call time, not graph build time."""
    graph = build_graph(tools=[])
    assert graph is not None


def test_graph_contains_all_expected_nodes() -> None:
    graph = build_graph(tools=[])
    node_names = set(graph.get_graph().nodes.keys())
    assert EXPECTED_NODES.issubset(node_names)


def test_get_initial_state_shape() -> None:
    state = get_initial_state("test query", "session-123", max_sources=15)

    assert state["query"] == "test query"
    assert state["session_id"] == "session-123"
    assert state["max_sources"] == 15
    assert state["iteration_count"] == 0
    assert state["next_agent"] == "researcher"
    assert state["final_report"] is None
    assert state["critic_feedback"] is None
    assert state["cache_hit"] is False
    assert state["research_results"] == []
    assert state["analysis_results"] == []
    assert state["sources"] == []


def test_get_initial_state_seeds_first_message() -> None:
    state = get_initial_state("What is MCP?", "session-1")
    assert len(state["messages"]) == 1
    assert state["messages"][0].content == "What is MCP?"


def test_get_initial_state_default_max_sources() -> None:
    state = get_initial_state("query", "session-1")
    assert state["max_sources"] == 10
