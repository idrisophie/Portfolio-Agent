# Northstar — Portfolio Agents

Northstar is a local portfolio-analysis app with a French React/Vite dashboard
and a Python/FastAPI backend. A LangGraph workflow validates portfolio
positions, retrieves market information, and generates a deterministic English
report. The dashboard streams agent status and research events as the workflow
runs.

## Features

- Portfolio selection from `data/` or temporary JSON upload.
- Live view of the supervisor, agents, timeline, prices, citations, and elapsed
  time.
- Offline mock mode for testing without network access or API keys. Mock prices
  are examples, not current market data.
- Optional Yahoo Finance price lookup and Tavily news search.
- English Markdown report with sourced market claims and download action.
- Performance and sector weights are omitted where currency or price data
  cannot be verified.

The report writer is deterministic; no language-model key is needed. The
analysis is informational and is not personalized financial advice.

## Requirements

- Python 3.11 or newer
- Node.js 22.12 or newer
- Docker Desktop only if using Docker Compose

## Run locally

Install the Python dependencies in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

In the first terminal, start the API:

```powershell
uvicorn api:app --reload --port 8000
```

In a second terminal, start the React app:

```powershell
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Vite proxies `/api`
requests to the backend at port 8000; the API documentation is available at
[http://localhost:8000/docs](http://localhost:8000/docs).

The dashboard starts in mock mode. Switch off **Mode mock** to request real
prices from Yahoo Finance. To enable recent-news search, set `TAVILY_API_KEY` in
a local `.env` file. Start from `.env.example`; do not commit `.env` or put
credentials in source control.

An optional earlier Streamlit interface remains available with
`streamlit run app.py` on port 8501.

## Run with Docker

From the project root:

```powershell
docker compose up --build
```

Open [http://localhost:5173](http://localhost:5173). The API listens on port
8000. Set `TAVILY_API_KEY` in the environment or a local `.env` file to enable
news; do not bake credentials into the image.

## Portfolio JSON format

Choose a `.json` file from `data/`, or upload one in the dashboard. The file
must contain a list of positions. Required fields are `symbol`, `sector`,
`quantity`, `purchase_price`, `total_invested`, and `purchase_date`. Include
`currency` (for example `USD`) to calculate sector weights and performance
against cost basis. The app does not combine mixed or missing currencies
without a sourced exchange rate.

Example:

```json
[
  {
    "symbol": "AAPL",
    "sector": "Technology",
    "quantity": 10,
    "purchase_price": 180.0,
    "total_invested": 1800.0,
    "purchase_date": "2023-02-14",
    "currency": "USD"
  }
]
```

## CLI report

Create an offline mock report:

```powershell
python main.py --portfolio data/portfolio.json
```

Fetch live prices and optional news:

```powershell
python main.py --portfolio data/portfolio.json --live
```

The default output is `outputs/rapport_final.md`; use `--output` to choose
another path.

## Project layout

```text
portfolio-agent/
├── api.py                 # FastAPI endpoints and Server-Sent Events
├── app.py                 # Optional Streamlit interface
├── data/                  # Example JSON portfolios
├── frontend/
│   ├── src/App.tsx         # React dashboard and workflow view
│   ├── src/main.tsx        # React entry point
│   ├── src/style.css       # Responsive light/dark styling
│   └── vite.config.ts      # Vite dev server and API proxy
├── src/
│   ├── agents/             # Portfolio, market, and report agents
│   ├── tools/              # Validation, prices, and news search
│   ├── graph.py            # LangGraph workflow
│   └── supervisor.py       # Agent routing
├── tests/                  # Python tests, including API stream tests
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── requirements.txt
```

## Validate changes

Run the Python tests:

```powershell
python -m pytest
```

Build and type-check the frontend:

```powershell
cd frontend
npm run build
```
