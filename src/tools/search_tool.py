from __future__ import annotations

import os
from typing import Any


def tavily_tool(query: str) -> list[dict[str, str]]:
    """Search recent news, returning sourced results or none when unconfigured."""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return []

    from tavily import TavilyClient

    response: Any = TavilyClient(api_key).search(
        query,
        topic="news",
        time_range="month",
        max_results=5,
        include_answer=False,
        timeout=15,
    )
    results = response.get("results", []) if isinstance(response, dict) else response
    if isinstance(results, dict):
        results = results.get("results", [])
    if not isinstance(results, list):
        raise ValueError("Tavily returned results in an unsupported format")

    normalized = []
    for item in results:
        if not isinstance(item, dict):
            continue
        result = {
            "title": str(item.get("title", "Market result")),
            "summary": str(item.get("content", item.get("snippet", ""))),
            "url": str(item.get("url", "")),
        }
        if item.get("published_date"):
            result["published_date"] = str(item["published_date"])
        normalized.append(result)
    return normalized
