import sys
from types import ModuleType

from src.tools.search_tool import tavily_tool


def test_tavily_tool_returns_empty_results_without_api_key(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)

    assert tavily_tool("market outlook") == []


def test_tavily_tool_normalizes_results(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    tavily_module = ModuleType("tavily")

    class FakeTavilyClient:
        def __init__(self, api_key):
            assert api_key == "test-key"

        def search(self, query, **kwargs):
            assert query == "market outlook"
            assert kwargs == {
                "topic": "news",
                "time_range": "month",
                "max_results": 5,
                "include_answer": False,
                "timeout": 15,
            }
            return {
                "results": [
                    {
                        "title": "Market news",
                        "content": "Market summary",
                        "url": "https://example.com",
                    }
                ]
            }

    tavily_module.TavilyClient = FakeTavilyClient
    monkeypatch.setitem(sys.modules, "tavily", tavily_module)

    assert tavily_tool("market outlook") == [
        {
            "title": "Market news",
            "summary": "Market summary",
            "url": "https://example.com",
        }
    ]
