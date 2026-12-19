import json

from fastapi.testclient import TestClient

from api import app


client = TestClient(app)


def _events(response_text):
    return [
        json.loads(frame.removeprefix("data: ").strip())
        for frame in response_text.split("\n\n")
        if frame.startswith("data: ")
    ]


def test_health_and_portfolio_catalog():
    assert client.get("/api/health").json() == {"status": "ok"}

    catalog = client.get("/api/portfolios")

    assert catalog.status_code == 200
    assert any(item["name"] == "portfolio.json" for item in catalog.json()["portfolios"])


def test_mock_analysis_streams_agent_updates_and_report():
    response = client.post(
        "/api/analyze",
        json={
            "portfolio_file": "portfolio.json",
            "query": "Assess diversification",
            "mock_mode": True,
        },
    )

    events = _events(response.text)
    completed = next(event for event in events if event["type"] == "complete")
    agents = {
        event["node"]
        for event in events
        if event["type"] == "agent" and event["status"] == "completed"
    }

    assert response.status_code == 200
    assert agents == {
        "read_portfolio_agent",
        "search_agent",
        "doc_writer_agent",
    }
    assert "Investment Portfolio Analysis" in completed["result"]["report"]
    assert completed["result"]["market_data"][0]["is_mock"] is True


def test_analysis_rejects_path_traversal():
    response = client.post(
        "/api/analyze",
        json={"portfolio_file": "../portfolio.json", "mock_mode": True},
    )

    assert response.status_code == 400
