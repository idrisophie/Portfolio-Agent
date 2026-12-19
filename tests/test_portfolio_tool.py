import json

from src.tools.portfolio_tool import read_portfolio_file, summarize_portfolio


def test_read_portfolio_normalizes_symbols_and_reports_invalid_rows(tmp_path):
    path = tmp_path / "portfolio.json"
    path.write_text(
        json.dumps(
            [
                {
                    "symbol": " aapl ",
                    "sector": "Technology",
                    "quantity": 2,
                    "purchase_price": 100,
                    "total_invested": 200,
                    "purchase_date": "2024-01-01",
                },
                {"symbol": "MSFT"},
            ]
        ),
        encoding="utf-8",
    )

    portfolio, errors = read_portfolio_file(path)

    assert portfolio[0]["symbol"] == "AAPL"
    assert len(portfolio) == 1
    assert errors == [
        "Position 2 is missing: purchase_date, purchase_price, quantity, sector, total_invested"
    ]


def test_read_portfolio_rejects_non_list_json(tmp_path):
    path = tmp_path / "portfolio.json"
    path.write_text('{"symbol": "AAPL"}', encoding="utf-8")

    portfolio, errors = read_portfolio_file(path)

    assert portfolio == []
    assert errors == ["Portfolio JSON must be a list of investment positions"]


def test_summary_calculates_total_and_sector_weights():
    portfolio, errors = read_portfolio_file("data/portfolio.json")

    summary = summarize_portfolio(portfolio)

    assert errors == []
    assert summary["position_count"] == 4
    assert summary["total_invested"] == 9280.41
    assert summary["sector_weights"] == {
        "Technology": 41.05,
        "Healthcare": 33.58,
        "Fixed Income": 25.38,
    }
