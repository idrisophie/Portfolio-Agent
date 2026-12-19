from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from src.state import PortfolioPosition


def read_portfolio_file(path: str | Path) -> tuple[list[PortfolioPosition], list[str]]:
    """Read and validate portfolio positions from a JSON file."""
    portfolio_path = Path(path)
    if not portfolio_path.exists():
        return [], [f"Portfolio file not found: {portfolio_path}"]
    if not portfolio_path.is_file():
        return [], [f"Portfolio path is not a file: {portfolio_path}"]

    try:
        data = json.loads(portfolio_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [], [f"Invalid portfolio JSON: {exc}"]
    except OSError as exc:
        return [], [f"Could not read portfolio file: {exc}"]

    if not isinstance(data, list):
        return [], ["Portfolio JSON must be a list of investment positions"]

    required = {
        "symbol",
        "sector",
        "quantity",
        "purchase_price",
        "total_invested",
        "purchase_date",
    }
    portfolio: list[PortfolioPosition] = []
    errors: list[str] = []

    for index, item in enumerate(data):
        if not isinstance(item, dict):
            errors.append(f"Position {index + 1} must be a JSON object")
            continue
        missing = sorted(required - item.keys())
        if missing:
            errors.append(f"Position {index + 1} is missing: {', '.join(missing)}")
            continue
        try:
            position: PortfolioPosition = {
                "symbol": str(item["symbol"]).strip().upper(),
                "sector": str(item["sector"]).strip(),
                "quantity": float(item["quantity"]),
                "purchase_price": float(item["purchase_price"]),
                "total_invested": float(item["total_invested"]),
                "purchase_date": str(item["purchase_date"]),
                "currency": str(item.get("currency", "")).strip().upper(),
            }
        except (TypeError, ValueError) as exc:
            errors.append(
                f"Position {index + 1} contains invalid numeric data: {exc}"
            )
            continue
        if not all(
            math.isfinite(position[field])
            for field in ("quantity", "purchase_price", "total_invested")
        ):
            errors.append(f"Position {index + 1} contains non-finite numeric data")
            continue
        if any(
            position[field] <= 0
            for field in ("quantity", "purchase_price", "total_invested")
        ):
            errors.append(f"Position {index + 1} contains non-positive numeric data")
            continue
        if not position["symbol"] or not position["sector"]:
            errors.append(f"Position {index + 1} has an empty symbol or sector")
            continue
        portfolio.append(position)

    return portfolio, errors


def summarize_portfolio(portfolio: list[PortfolioPosition]) -> dict[str, Any]:
    currencies = {position.get("currency", "") for position in portfolio}
    currency_consistent = len(currencies) <= 1 and all(
        position.get("currency") for position in portfolio
    )
    aggregation_error = None if currency_consistent else "currency_missing_or_mixed"
    total = (
        sum(position["total_invested"] for position in portfolio)
        if currency_consistent
        else None
    )
    if total is not None and not math.isfinite(total):
        aggregation_error = "numeric_range_exceeded"
        total = None
    sector_totals: dict[str, float] = {}
    if aggregation_error is None:
        for position in portfolio:
            sector = position["sector"]
            sector_totals[sector] = (
                sector_totals.get(sector, 0.0) + position["total_invested"]
            )

    sector_weights = {
        sector: round((amount / total) * 100, 2) if total else 0.0
        for sector, amount in sorted(
            sector_totals.items(), key=lambda entry: (-entry[1], entry[0])
        )
    }
    concentration = (
        max(sector_weights.values(), default=0.0)
        if aggregation_error is None
        else None
    )
    return {
        "position_count": len(portfolio),
        "total_invested": round(total, 2) if total is not None else None,
        "sector_weights": sector_weights,
        "concentration": round(concentration, 2) if concentration is not None else None,
        "currency_consistent": currency_consistent,
        "aggregation_error": aggregation_error,
    }
