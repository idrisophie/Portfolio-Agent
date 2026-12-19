from __future__ import annotations

from typing import Literal

from src.state import AgentState


def team_supervisor(state: AgentState) -> Literal[
    "read_portfolio_agent", "search_agent", "doc_writer_agent", "end"
]:
    """Route work through each agent, then end once a report is available."""
    if "portfolio" not in state:
        return "read_portfolio_agent"
    if "market_insights" not in state:
        return "search_agent"
    if "report" not in state:
        return "doc_writer_agent"
    return "end"
