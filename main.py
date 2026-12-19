from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from src.graph import run_analysis

load_dotenv()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="LangGraph multi-agent portfolio analyzer"
    )
    parser.add_argument(
        "--portfolio",
        default="data/portfolio.json",
        help="Path to the portfolio JSON file",
    )
    parser.add_argument(
        "--query",
        default="Analyze diversification and risk",
        help="Analysis request",
    )
    parser.add_argument(
        "--output",
        default="outputs/rapport_final.md",
        help="Markdown report path",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Fetch live prices and, if configured, search current news",
    )
    args = parser.parse_args()

    result = run_analysis(args.portfolio, args.query, mock_mode=not args.live)
    for error in result.get("errors", []):
        print(f"Warning: {error}")
    if "report" not in result:
        raise SystemExit("The report could not be generated")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(result["report"], encoding="utf-8")
    print(f"Report written to {output.resolve()}")


if __name__ == "__main__":
    main()
