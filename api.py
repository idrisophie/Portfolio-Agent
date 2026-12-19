from __future__ import annotations

import json
import logging
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, model_validator

from src.graph import stream_analysis
from src.tools.portfolio_tool import read_portfolio_file, summarize_portfolio


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
load_dotenv(ROOT / ".env")
logger = logging.getLogger(__name__)

app = FastAPI(title="Northstar Portfolio API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class AnalysisRequest(BaseModel):
    portfolio_file: str | None = None
    positions: list[dict[str, Any]] | None = None
    query: str = "Assess diversification and risk"
    mock_mode: bool = True

    @model_validator(mode="after")
    def require_portfolio_source(self) -> AnalysisRequest:
        if (self.portfolio_file is None) == (self.positions is None):
            raise ValueError("Provide exactly one of portfolio_file or positions")
        return self


def _portfolio_path(name: str) -> Path:
    if Path(name).name != name or not name.lower().endswith(".json"):
        raise HTTPException(status_code=400, detail="Invalid portfolio filename")
    path = DATA_DIR / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Portfolio file not found")
    return path


def _sse(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False, allow_nan=False)}\n\n"


def _analysis_events(request: AnalysisRequest) -> Iterator[str]:
    started = time.monotonic()
    temporary_directory: tempfile.TemporaryDirectory[str] | None = None
    if request.portfolio_file is not None:
        portfolio_path = _portfolio_path(request.portfolio_file)
    else:
        temporary_directory = tempfile.TemporaryDirectory(prefix="northstar-")
        portfolio_path = Path(temporary_directory.name) / "portfolio.json"
        portfolio_path.write_text(
            json.dumps(request.positions, ensure_ascii=False),
            encoding="utf-8",
        )

    state: dict[str, Any] = {}
    next_agent = {
        "read_portfolio_agent": "search_agent",
        "search_agent": "doc_writer_agent",
    }
    node_labels = {
        "read_portfolio_agent": "Lecteur de portefeuille",
        "search_agent": "Agent de recherche",
        "doc_writer_agent": "Rédacteur du rapport",
    }
    try:
        yield _sse(
            {
                "type": "timeline",
                "message": "Le superviseur lance l’analyse du portefeuille.",
                "elapsed": 0,
            }
        )
        yield _sse(
            {
                "type": "agent",
                "node": "read_portfolio_agent",
                "status": "running",
            }
        )
        for update in stream_analysis(
            str(portfolio_path),
            request.query,
            mock_mode=request.mock_mode,
        ):
            for node, node_result in update.items():
                if node not in node_labels:
                    continue
                state.update(node_result)
                elapsed = round(time.monotonic() - started, 2)
                yield _sse(
                    {
                        "type": "agent",
                        "node": node,
                        "status": "completed",
                        "elapsed": elapsed,
                    }
                )
                if node == "read_portfolio_agent":
                    summary = state.get("portfolio_summary", {})
                    total = summary.get("total_invested")
                    message = (
                        f"Portefeuille validé : {summary.get('position_count', 0)} "
                        f"positions."
                    )
                    if total is not None:
                        message += f" Coût investi : {total:,.2f}."
                    for error in state.get("errors", []):
                        yield _sse(
                            {
                                "type": "timeline",
                                "message": f"Validation : {error}",
                                "elapsed": elapsed,
                            }
                        )
                elif node == "search_agent":
                    message = "Recherche des cours et des actualités terminée."
                    for quote in state.get("market_data", []):
                        if quote.get("price"):
                            yield _sse(
                                {
                                    "type": "timeline",
                                    "message": (
                                        f"{quote['symbol']} : {quote['price']:,.2f} "
                                        f"{quote.get('currency', '')} — "
                                        f"{quote.get('source', 'source non précisée')}."
                                    ),
                                    "elapsed": elapsed,
                                }
                            )
                        elif quote.get("error"):
                            yield _sse(
                                {
                                    "type": "timeline",
                                    "message": f"{quote['symbol']} : {quote['error']}",
                                    "elapsed": elapsed,
                                }
                            )
                    for insight in state.get("market_insights", []):
                        if insight.get("url"):
                            yield _sse(
                                {
                                    "type": "timeline",
                                    "message": (
                                        f"Actualité : {insight.get('title', 'Résultat')} "
                                        f"— {insight['url']}"
                                    ),
                                    "elapsed": elapsed,
                                }
                            )
                else:
                    message = "Rapport anglais généré à partir des données validées."

                yield _sse(
                    {
                        "type": "timeline",
                        "message": f"{node_labels[node]} terminé. {message}",
                        "elapsed": elapsed,
                    }
                )
                if node in next_agent:
                    yield _sse(
                        {
                            "type": "agent",
                            "node": next_agent[node],
                            "status": "running",
                        }
                    )

        yield _sse(
            {
                "type": "complete",
                "elapsed": round(time.monotonic() - started, 2),
                "result": state,
            }
        )
    except Exception as exc:
        logger.exception("Portfolio analysis stream failed")
        yield _sse(
            {
                "type": "error",
                "message": str(exc),
                "elapsed": round(time.monotonic() - started, 2),
            }
        )
    finally:
        if temporary_directory is not None:
            temporary_directory.cleanup()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/portfolios")
def list_portfolios() -> dict[str, list[dict[str, Any]]]:
    portfolios = []
    for path in sorted(DATA_DIR.glob("*.json")):
        positions, errors = read_portfolio_file(path)
        portfolios.append(
            {
                "name": path.name,
                "positions": positions,
                "summary": summarize_portfolio(positions),
                "errors": errors,
            }
        )
    return {"portfolios": portfolios}


@app.post("/api/analyze")
def analyze(request: AnalysisRequest) -> StreamingResponse:
    if request.portfolio_file is not None:
        _portfolio_path(request.portfolio_file)
    if request.positions is not None and not request.positions:
        raise HTTPException(status_code=400, detail="Portfolio positions cannot be empty")
    return StreamingResponse(
        _analysis_events(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
