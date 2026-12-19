from __future__ import annotations

from typing import Any

from src.state import AgentState
from src.tools.portfolio_tool import read_portfolio_file, summarize_portfolio


def read_portfolio_agent(state: AgentState) -> dict[str, Any]:
    portfolio, errors = read_portfolio_file(state["portfolio_path"])
    return {
        "portfolio": portfolio,
        "portfolio_summary": summarize_portfolio(portfolio),
        "errors": state.get("errors", []) + errors,
    }
