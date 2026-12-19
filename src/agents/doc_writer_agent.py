from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote, urlparse

from src.state import AgentState


def _escape_markdown_text(value: str) -> str:
    text = " ".join(value.split())
    return re.sub(r"([\\`*_{}\[\]()#+.!|>])", r"\\\1", text)


def _citation(item: dict[str, Any]) -> str:
    if item.get("is_mock") and str(item.get("source_url", "")).startswith("mock://"):
        return "([simulation data](#mock-data))"
    url = str(item.get("source_url", ""))
    if urlparse(url).scheme == "https" and urlparse(url).netloc:
        safe_url = quote(url, safe=":/?&=#%+;,@!$'*.-_~")
        return f"([{item.get('source', 'Source')}]({safe_url}))"
    return ""


def _validated_quotes(state: AgentState) -> dict[str, dict[str, Any]]:
    requested = {position["symbol"] for position in state.get("portfolio", [])}
    quotes: dict[str, dict[str, Any]] = {}
    for item in state.get("market_data", []):
        symbol = str(item.get("symbol", ""))
        try:
            price = float(item["price"])
        except (KeyError, TypeError, ValueError):
            continue
        if (
            symbol not in requested
            or not math.isfinite(price)
            or price <= 0
            or not _citation(item)
        ):
            continue
        quotes[symbol] = {**item, "price": price}
    return quotes


def _price_date(item: dict[str, Any]) -> str:
    timestamp = item.get("price_date")
    if isinstance(timestamp, (int, float)):
        try:
            return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d")
        except (OverflowError, OSError, ValueError):
            return "date not provided"
    return "date not provided"


def _create_report(state: AgentState) -> str:
    summary = state.get("portfolio_summary", {})
    portfolio = state.get("portfolio", [])
    insights = state.get("market_insights", [])
    quotes = _validated_quotes(state)
    sectors = summary.get("sector_weights", {})
    invested_amount = summary.get("total_invested")
    total_invested = (
        float(invested_amount) if invested_amount is not None else None
    )
    concentration_value = summary.get("concentration")
    concentration = (
        float(concentration_value) if concentration_value is not None else None
    )
    aggregation_error = summary.get("aggregation_error")
    is_mock = any(item.get("is_mock") for item in quotes.values())

    sector_lines = "\n".join(
        f"- **{sector}:** {weight:.2f}%"
        for sector, weight in sectors.items()
    ) or "- No valid positions"
    holding_lines = []
    values_by_currency: dict[str, float] = {}
    all_quotes_available = bool(portfolio)
    all_cost_currencies_match = bool(portfolio)
    used_quotes: list[dict[str, Any]] = []
    for position in portfolio:
        quote = quotes.get(position["symbol"])
        if quote is None:
            all_quotes_available = False
            holding_lines.append(
                f"- **{position['symbol']}:** no verified price available."
            )
            continue
        currency = str(quote.get("currency", "")).strip()
        if not currency:
            all_quotes_available = False
            holding_lines.append(
                f"- **{position['symbol']}:** no verified quote currency available."
            )
            continue
        market_value = quote["price"] * position["quantity"]
        if not math.isfinite(market_value):
            all_quotes_available = False
            all_cost_currencies_match = False
            holding_lines.append(
                f"- **{position['symbol']}:** market value could not be safely "
                f"calculated. {_citation(quote)}"
            )
            continue
        currency_total = values_by_currency.get(currency, 0.0) + market_value
        if not math.isfinite(currency_total):
            all_quotes_available = False
            holding_lines.append(
                f"- **{position['symbol']}:** combined value is outside the "
                f"supported numeric range. {_citation(quote)}"
            )
            continue
        values_by_currency[currency] = currency_total
        used_quotes.append(quote)
        if position.get("currency") == currency:
            gain = market_value - position["total_invested"]
            gain_pct = (gain / position["total_invested"]) * 100
            if math.isfinite(gain_pct):
                performance_text = (
                    f"change from supplied cost basis: {gain:+,.2f} {currency} "
                    f"({gain_pct:+.2f}%)."
                )
            else:
                all_cost_currencies_match = False
                performance_text = (
                    "change not calculated because the return is outside the "
                    "supported numeric range."
                )
        else:
            all_cost_currencies_match = False
            performance_text = (
                "change not calculated because the cost-basis currency is "
                "missing or differs from the quote currency."
            )
        holding_lines.append(
            f"- **{position['symbol']}:** {position['quantity']:,.4g} units × "
            f"{quote['price']:,.2f} {currency} = {market_value:,.2f} {currency}; "
            f"{performance_text} {_citation(quote)} "
            f"Price date: {_price_date(quote)}."
        )
    if not holding_lines:
        holding_lines = ["- No valid holdings were found."]

    if all_quotes_available and len(values_by_currency) == 1:
        currency, market_value = next(iter(values_by_currency.items()))
        total_citations = " ".join(_citation(quote) for quote in used_quotes)
        performance = f"- Estimated current value: **{market_value:,.2f} {currency}**. {total_citations}\n"
        if all_cost_currencies_match and total_invested is not None:
            total_change = market_value - total_invested
            total_return = (total_change / total_invested * 100) if total_invested else 0
            if math.isfinite(total_return):
                performance += (
                    f"- Change versus supplied cost basis: **{total_change:+,.2f} {currency} "
                    f"({total_return:+.2f}%)**. {total_citations}\n"
                    "- This is an unrealized estimate based on the latest retrieved daily "
                    f"closes; it excludes fees, taxes, income, and cash flows. {total_citations}"
                )
            else:
                performance += (
                    "- Overall change is not calculated because the return is "
                    "outside the supported numeric range."
                )
        else:
            performance += (
                "- Overall change is not calculated because portfolio cost basis "
                "is missing a matching currency or cannot be combined."
            )
    elif all_quotes_available:
        performance = (
            "- Quotes use different currencies. A combined portfolio value or "
            "return is not calculated without a sourced currency conversion."
        )
    else:
        performance = (
            "- An overall current value and return cannot be verified because "
            "one or more holdings do not have a sourced quote. No portfolio "
            "performance figure is estimated."
        )

    news_lines = []
    for item in insights:
        title = _escape_markdown_text(str(item.get("title", "Market result")))
        summary_text = _escape_markdown_text(str(item.get("summary", "")))
        url = str(item.get("url", ""))
        parsed = urlparse(url)
        if summary_text and parsed.scheme == "https" and parsed.netloc:
            safe_url = quote(url, safe=":/?&=#%+;,@!$'*.-_~")
            news_lines.append(f"- {summary_text} ([{title}]({safe_url})).")
    news_text = "\n".join(news_lines) or (
        "- No recent news with a verifiable source was retrieved for the past month."
    )

    if concentration is None:
        recommendation = (
            "Resolve portfolio currency or numeric-range issues before "
            "evaluating sector weights or setting a rebalancing target."
        )
    elif concentration >= 50:
        recommendation = (
            "Review whether the largest sector's weight is consistent with your "
            "risk tolerance; consider gradual diversification rather than "
            "reacting to short-term news."
        )
    elif concentration >= 35:
        recommendation = (
            "Monitor the largest sector allocation and rebalance gradually if "
            "it exceeds your target."
        )
    else:
        recommendation = (
            "Keep a written allocation target and rebalance periodically to "
            "maintain the current spread across sectors."
        )
    recommendations = [
        recommendation,
        "Check each position against your investment horizon, liquidity needs, "
        "and risk tolerance before making changes.",
        "Consider taxes, transaction costs, and professional advice before "
        "trading; this report is informational, not personalized financial advice.",
    ]

    mock_note = (
        "\n\n> **Simulation mode:** all displayed mock quotes are illustrative "
        "test values, not real or current market prices. See "
        "[mock-data](#mock-data)."
        if is_mock
        else ""
    )
    invested_display = (
        f"{total_invested:,.2f}"
        if total_invested is not None
        else (
            "not calculated (numeric range exceeded)"
            if aggregation_error == "numeric_range_exceeded"
            else "not combined (currency missing or mixed)"
        )
    )
    concentration_display = (
        f"{concentration:.2f}%"
        if concentration is not None
        else (
            "not calculated (numeric range exceeded)"
            if aggregation_error == "numeric_range_exceeded"
            else "not calculated (currency missing or mixed)"
        )
    )
    return (
        "# Investment Portfolio Analysis\n\n"
        "## Introduction on market landscape\n\n"
        "This report separates figures calculated from the supplied portfolio "
        "file from market observations. In simulation mode, displayed quotes "
        "are illustrative mock values. Missing or unverifiable prices are not "
        "estimated.\n\n"
        "## Portfolio Overview\n\n"
        f"- Positions: {summary.get('position_count', 0)}\n"
        f"- Total invested (from supplied file; currency as recorded): "
        f"{invested_display}\n"
        f"- Largest sector weight: "
        f"{concentration_display}\n\n"
        "### Sector allocation\n"
        f"{sector_lines}\n\n"
        "### Holdings and sourced prices\n"
        f"{chr(10).join(holding_lines)}\n\n"
        "## Investment Strategy\n\n"
        + (
            f"The largest sector represents {concentration:.2f}% of the invested "
            "amount recorded in the supplied portfolio. Sector weights are "
            "calculated from that file; they do not represent a market forecast.\n\n"
            if concentration is not None
            else (
                "Sector weights are not combined because portfolio amounts "
                "exceed the supported numeric range.\n\n"
                if aggregation_error == "numeric_range_exceeded"
                else "Sector weights are not combined because portfolio currency "
                "information is missing or mixed; no conversion has been assumed.\n\n"
            )
        )
        + "## Performance Analysis\n\n"
        f"{performance}\n\n"
        "### Recent market news (past month)\n"
        f"{news_text}\n\n"
        "## Recommendations\n\n"
        + "\n".join(f"{index}. {item}" for index, item in enumerate(recommendations, 1))
        + "\n\n"
        "## Conclusion\n\n"
        "Use the supplied holdings and sourced or explicitly simulated quotes "
        "as a starting point for review. Do not treat unavailable data or "
        "simulated quotes as current market information."
        f"{mock_note}\n\n"
        "## References\n\n"
        "- Portfolio holdings and cost basis: user-supplied portfolio file.\n"
        "- Market quotes and news: citations are attached to each sourced "
        "market observation above.\n"
        + (
            "### Mock data\n\n"
            "Illustrative sample quotes only; not real or current market prices.\n"
            if is_mock
            else ""
        )
    )


def doc_writer_agent(state: AgentState) -> dict[str, Any]:
    """Write a deterministic report so market figures cannot be model-invented."""
    return {"report": _create_report(state)}
