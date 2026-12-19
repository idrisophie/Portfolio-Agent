from __future__ import annotations

from src.agents.doc_writer_agent import doc_writer_agent
from src.agents.read_portfolio_agent import read_portfolio_agent
from src.agents.search_agent import search_agent
from src.state import AgentState
from src.supervisor import team_supervisor


def build_graph():
    try:
        from langgraph.graph import END, START, StateGraph
    except ImportError as exc:
        raise RuntimeError(
            "LangGraph is not installed. Run: pip install -r requirements.txt"
        ) from exc

    graph = StateGraph(AgentState)
    graph.add_node("team_supervisor", lambda state: {})
    graph.add_node("read_portfolio_agent", read_portfolio_agent)
    graph.add_node("search_agent", search_agent)
    graph.add_node("doc_writer_agent", doc_writer_agent)

    graph.add_edge(START, "team_supervisor")
    graph.add_conditional_edges(
        "team_supervisor",
        team_supervisor,
        {
            "read_portfolio_agent": "read_portfolio_agent",
            "search_agent": "search_agent",
            "doc_writer_agent": "doc_writer_agent",
            "end": END,
        },
    )
    for node in (
        "read_portfolio_agent",
        "search_agent",
        "doc_writer_agent",
    ):
        graph.add_edge(node, "team_supervisor")
    return graph.compile()


def run_analysis(
    portfolio_path: str,
    query: str = "",
    mock_mode: bool = True,
) -> AgentState:
    return build_graph().invoke(
        {
            "portfolio_path": str(portfolio_path),
            "query": query,
            "mock_mode": mock_mode,
        }
    )


def stream_analysis(
    portfolio_path: str,
    query: str = "",
    mock_mode: bool = False,
):
    """Yield node updates as the portfolio analysis graph runs."""
    return build_graph().stream(
        {
            "portfolio_path": str(portfolio_path),
            "query": query,
            "mock_mode": mock_mode,
        },
        stream_mode="updates",
    )
