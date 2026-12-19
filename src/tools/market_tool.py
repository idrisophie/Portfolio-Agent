from __future__ import annotations

import json
import math
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


def get_mock_prices(symbols: list[str]) -> list[dict[str, Any]]:
    """Return clearly-labelled demo quotes for the bundled sample portfolio."""
    demo_quotes = {
        "AAPL": (228.28, "USD"),
        "MSFT": (496.45, "USD"),
        "JNJ": (171.10, "USD"),
        "BND": (73.44, "USD"),
    }
    return [
        {
            "symbol": symbol,
            "price": demo_quotes[symbol][0],
            "currency": demo_quotes[symbol][1],
            "source": "Mock quote (simulation only)",
            "source_url": "mock://portfolio-analysis/sample-data",
            "is_mock": True,
        }
        for symbol in symbols
        if symbol in demo_quotes
    ]


def get_live_price(symbol: str) -> dict[str, Any]:
    """Fetch the latest available daily close and its Yahoo Finance citation."""
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        f"{quote(symbol, safe='')}?range=5d&interval=1d"
    )
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"symbol": symbol, "error": f"Price lookup failed: {exc}"}

    try:
        result = payload["chart"]["result"][0]
        quote_data = result["indicators"]["quote"][0]
        observations = [
            (timestamp, close)
            for timestamp, close in zip(
                result.get("timestamp", []), quote_data["close"]
            )
            if close is not None
        ]
        if not observations:
            raise ValueError("No closing prices were returned")
        timestamp, close = observations[-1]
        price = float(close)
        if not math.isfinite(price) or price <= 0:
            raise ValueError("The closing price was not finite and positive")
        currency = str(result["meta"].get("currency", "")).strip()
        if not currency:
            raise ValueError("The quote did not include a currency")
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        return {"symbol": symbol, "error": f"Invalid price data: {exc}"}

    return {
        "symbol": symbol,
        "price": price,
        "currency": currency,
        "source": "Yahoo Finance daily close",
        "source_url": url,
        "is_mock": False,
        "price_date": timestamp,
    }
