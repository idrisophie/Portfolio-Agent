from src.agents.doc_writer_agent import doc_writer_agent
from src.tools.portfolio_tool import summarize_portfolio


def _position(currency="USD"):
    return {
        "symbol": "AAPL",
        "sector": "Technology",
        "quantity": 2,
        "purchase_price": 100,
        "total_invested": 200,
        "purchase_date": "2024-01-01",
        "currency": currency,
    }


def test_report_cites_price_claim_and_requires_matching_cost_currency():
    state = {
        "portfolio": [_position()],
        "portfolio_summary": {
            "position_count": 1,
            "total_invested": 200,
            "sector_weights": {"Technology": 100},
            "concentration": 100,
        },
        "market_data": [
            {
                "symbol": "AAPL",
                "price": 120,
                "currency": "USD",
                "source": "Yahoo Finance daily close",
                "source_url": "https://query1.finance.yahoo.com/chart/AAPL",
                "is_mock": False,
            },
            {
                "symbol": "AAPL",
                "price": 999999,
                "currency": "USD",
                "source": "Uncited claim",
                "source_url": "",
            },
        ],
        "market_insights": [
            {"title": "Uncited news", "summary": "Unsupported news", "url": ""}
        ],
    }

    report = doc_writer_agent(state)["report"]

    assert "240.00 USD" in report
    assert "20.00%" in report
    assert "[Yahoo Finance daily close](https://query1.finance.yahoo.com/chart/AAPL)" in report
    assert "999999" not in report
    assert "Unsupported news" not in report


def test_report_does_not_calculate_returns_without_matching_cost_currency():
    position = _position(currency="")
    state = {
        "portfolio": [position],
        "portfolio_summary": {
            "position_count": 1,
            "total_invested": 200,
            "sector_weights": {"Technology": 100},
            "concentration": 100,
        },
        "market_data": [
            {
                "symbol": "AAPL",
                "price": 120,
                "currency": "USD",
                "source": "Mock quote (simulation only)",
                "source_url": "mock://portfolio-analysis/sample-data",
                "is_mock": True,
            }
        ],
        "market_insights": [],
    }

    report = doc_writer_agent(state)["report"]

    assert "240.00 USD" in report
    assert "change not calculated" in report
    assert "Simulation mode" in report


def test_mixed_currency_summary_does_not_combine_sector_weights():
    portfolio = [_position("USD"), {**_position("EUR"), "symbol": "SAP"}]

    summary = summarize_portfolio(portfolio)

    assert summary["total_invested"] is None
    assert summary["sector_weights"] == {}
    assert summary["concentration"] is None


def test_missing_currency_does_not_assume_sector_weights():
    summary = summarize_portfolio([_position(currency="")])

    assert summary["total_invested"] is None
    assert summary["sector_weights"] == {}
    assert summary["concentration"] is None


def test_summary_rejects_overflowed_portfolio_totals():
    portfolio = [
        {**_position(), "total_invested": 1e308},
        {**_position(), "symbol": "MSFT", "total_invested": 1e308},
    ]

    summary = summarize_portfolio(portfolio)

    assert summary["total_invested"] is None
    assert summary["sector_weights"] == {}
    assert summary["aggregation_error"] == "numeric_range_exceeded"


def test_report_omits_overflowed_market_value():
    position = {**_position(), "quantity": 1e308}
    state = {
        "portfolio": [position],
        "portfolio_summary": {
            "position_count": 1,
            "total_invested": 200,
            "sector_weights": {"Technology": 100},
            "concentration": 100,
        },
        "market_data": [
            {
                "symbol": "AAPL",
                "price": 1e308,
                "currency": "USD",
                "source": "Mock quote (simulation only)",
                "source_url": "mock://portfolio-analysis/sample-data",
                "is_mock": True,
            }
        ],
        "market_insights": [],
    }

    report = doc_writer_agent(state)["report"]

    assert "market value could not be safely calculated" in report
    assert "inf USD" not in report
