from __future__ import annotations

from typing import Any

from src.state import AgentState
from src.tools.market_tool import get_live_price, get_mock_prices
from src.tools.search_tool import tavily_tool


def search_agent(state: AgentState) -> dict[str, Any]:
    portfolio = state.get("portfolio", [])
    symbols_list = list(dict.fromkeys(position["symbol"] for position in portfolio))
    symbols = ", ".join(symbols_list)
    sectors = sorted({position["sector"] for position in portfolio})
    query = (
        "Search recent, dated company and sector news plus current market context "
        "for these portfolio assets: "
        f"{symbols}. User request: {state.get('query', '')}"
    )

    errors = state.get("errors", [])
    market_data: list[dict[str, Any]] = []
    if state.get("mock_mode", False):
        market_data = get_mock_prices(symbols_list)
        insights = []
    else:
        for symbol in symbols_list:
            quote_data = get_live_price(symbol)
            market_data.append(quote_data)
            if "error" in quote_data:
                errors = errors + [f"{symbol}: {quote_data['error']}"]
        try:
            insights = tavily_tool(query)
        except Exception as exc:
            errors = errors + [f"Tavily search failed: {exc}"]
            insights = []

    if not insights:
        insights = [
            {
                "title": "Offline market context",
                "summary": (
                    f"No recent news was retrieved for {symbols}. "
                    f"The portfolio spans {', '.join(sectors)}. "
                    "No external market commentary is included."
                ),
                "url": "",
            }
        ]

    return {
        "market_insights": insights,
        "market_data": market_data,
        "errors": errors,
    }
