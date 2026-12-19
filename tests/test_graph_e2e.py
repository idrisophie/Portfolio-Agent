from src.graph import run_analysis, stream_analysis


def test_graph_generates_report_with_required_sections(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    result = run_analysis("data/portfolio.json", "Assess diversification")

    assert result["portfolio_summary"]["position_count"] == 4
    assert result["market_insights"][0]["title"] == "Offline market context"
    assert "report" in result
    for heading in (
        "Introduction on market landscape",
        "Portfolio Overview",
        "Investment Strategy",
        "Performance Analysis",
        "Recommendations",
        "Conclusion",
        "References",
    ):
        assert heading in result["report"]


def test_graph_stream_emits_agent_updates():
    updates = list(
        stream_analysis("data/portfolio.json", "Assess diversification", mock_mode=True)
    )
    completed_nodes = {
        node for update in updates for node in update
    }

    assert {
        "read_portfolio_agent",
        "search_agent",
        "doc_writer_agent",
    }.issubset(completed_nodes)
