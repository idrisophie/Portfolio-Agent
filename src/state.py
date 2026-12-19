from __future__ import annotations

from typing import Any, TypedDict


class PortfolioPosition(TypedDict):
    symbol: str
    sector: str
    quantity: float
    purchase_price: float
    total_invested: float
    purchase_date: str
    currency: str


class AgentState(TypedDict, total=False):
    query: str
    portfolio_path: str
    mock_mode: bool
    portfolio: list[PortfolioPosition]
    portfolio_summary: dict[str, Any]
    market_insights: list[dict[str, Any]]
    market_data: list[dict[str, Any]]
    report: str
    route: str
    errors: list[str]
