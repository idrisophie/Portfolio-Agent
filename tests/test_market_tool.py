import json

from src.tools import market_tool


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_live_price_uses_latest_available_close_and_citation(monkeypatch):
    payload = {
        "chart": {
            "result": [
                {
                    "timestamp": [1700000000, 1700086400, 1700172800],
                    "indicators": {"quote": [{"close": [10.0, None, 12.5]}]},
                    "meta": {"currency": "USD"},
                }
            ],
            "error": None,
        }
    }
    monkeypatch.setattr(market_tool, "urlopen", lambda *_args, **_kwargs: _Response(payload))

    quote = market_tool.get_live_price("AAPL")

    assert quote["price"] == 12.5
    assert quote["currency"] == "USD"
    assert quote["price_date"] == 1700172800
    assert quote["source_url"].startswith("https://query1.finance.yahoo.com/")


def test_live_price_rejects_non_finite_values(monkeypatch):
    payload = {
        "chart": {
            "result": [
                {
                    "timestamp": [1700000000],
                    "indicators": {"quote": [{"close": [float("nan")]}]},
                    "meta": {"currency": "USD"},
                }
            ]
        }
    }
    monkeypatch.setattr(market_tool, "urlopen", lambda *_args, **_kwargs: _Response(payload))

    assert "error" in market_tool.get_live_price("AAPL")
