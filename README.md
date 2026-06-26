# KYC Macro Map

Personalized macro impact dashboard: **Finlight** (news trigger) → **yfinance** (market snapshot) → **Claude** (full bento map for your holdings).

REST-only — no WebSockets or webhooks.

## Setup

```bash
cd "d:\Vamsi\KYC\Macro map"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# Keys go in .env only (already created — do not commit)
```

Edit `.env` in the project root:

```
FINLIGHT_API_KEY=your_key
ANTHROPIC_API_KEY=your_key
```

Restart the server after saving `.env`.

## Portfolio & watchlist

Edit `data/sample_portfolio.json`:

- **holdings** — stocks you own (symbol, name, shares, value_inr)
- **watchlist** — stocks you track; each gets the same macro impact analysis as holdings

```json
"watchlist": [
  { "symbol": "ONGC", "name": "Oil and Natural Gas Corporation", "notes": "optional context for Claude" },
  "INFY"
]
```

Strings (`"INFY"`) or objects are both accepted.

## Run

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open http://localhost:8000

## API

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/trigger-candidates` | Top 5 macro headlines (newest first) for user to pick |
| GET | `/api/macro-map?trigger_index=0` | Build map for headline #1–#5 (`0`–`4`) |
| POST | `/api/macro-map` | Build map with `{ "trigger_index": 2, "portfolio": {...} }` |
| GET | `/api/portfolio` | Return default portfolio |
| GET | `/health` | Health check |

### Custom portfolio (POST)

```json
{
  "holdings": [
    { "symbol": "TCS", "name": "TCS", "exchange": "NSE", "shares": 12, "value_inr": 47052 }
  ],
  "watchlist": ["INFY", "ONGC"]
}
```

## Architecture

1. **Finlight** `POST /v2/articles` — macro categories (geopolitics, energy, commodities, economy)
2. **yfinance** — Brent proxy, Nifty, USD/INR, India VIX
3. **Claude** — structured JSON for all UI tiles (holdings, cascade, sectors, watchlist)
4. **Static UI** — renders JSON into the bento layout from your prototype

## Notes

- Finlight **basic** tier: title, summary, source (no `includeContent` / `includeEntities`).
- FII flow is **qualitative** only (no live FII API); Claude is instructed not to invent crore figures.
- First load takes ~15–30s (Finlight + Claude). Use Refresh to regenerate.
