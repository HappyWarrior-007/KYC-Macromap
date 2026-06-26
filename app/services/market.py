from __future__ import annotations

import logging
from typing import Any

import yfinance as yf

logger = logging.getLogger(__name__)

TICKERS = {
    "brent": "BZ=F",
    "nifty": "^NSEI",
    "usd_inr": "INR=X",
    "india_vix": "^INDIAVIX",
}


def _quote_snapshot(symbol: str) -> dict[str, Any] | None:
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.fast_info
        price = getattr(info, "last_price", None) or getattr(info, "lastPrice", None)
        prev = getattr(info, "previous_close", None) or getattr(info, "previousClose", None)

        if price is None:
            hist = ticker.history(period="5d")
            if hist.empty:
                return None
            price = float(hist["Close"].iloc[-1])
            prev = float(hist["Close"].iloc[-2]) if len(hist) > 1 else price
        else:
            price = float(price)
            prev = float(prev) if prev is not None else price

        change_pct = ((price - prev) / prev * 100) if prev else 0.0
        return {"price": price, "change_pct": round(change_pct, 2), "prev": prev}
    except Exception:
        logger.exception("Failed to fetch %s", symbol)
        return None


def fetch_market_snapshot() -> dict[str, Any]:
    """Best-effort live market context via yfinance (REST-only, no websockets)."""
    snapshot: dict[str, Any] = {"available": {}, "notes": []}

    brent = _quote_snapshot(TICKERS["brent"])
    if brent:
        snapshot["available"]["brent_usd"] = {
            "label": "Brent Crude",
            "subtitle": "ICE Futures proxy (BZ=F)",
            "value": f"${brent['price']:.2f}",
            "change_pct": brent["change_pct"],
        }
    else:
        snapshot["notes"].append("Brent crude quote unavailable")

    nifty = _quote_snapshot(TICKERS["nifty"])
    if nifty:
        snapshot["available"]["nifty"] = {
            "label": "Nifty 50",
            "subtitle": "NSE index",
            "value": f"{nifty['price']:,.0f}",
            "change_pct": nifty["change_pct"],
        }

    usd_inr = _quote_snapshot(TICKERS["usd_inr"])
    if usd_inr:
        snapshot["available"]["usd_inr"] = {
            "label": "USD/INR",
            "subtitle": "FX spot proxy",
            "value": f"₹{usd_inr['price']:.2f}",
            "change_pct": usd_inr["change_pct"],
        }

    vix = _quote_snapshot(TICKERS["india_vix"])
    if vix:
        snapshot["available"]["india_vix"] = {
            "label": "India VIX",
            "subtitle": "Fear index",
            "value": f"{vix['price']:.1f}",
            "change_pct": vix["change_pct"],
        }

    snapshot["fii_data_available"] = False
    snapshot["fii_note"] = (
        "No live FII flow API configured. Describe FII impact qualitatively "
        "from macro context; do not invent specific crore outflow numbers."
    )

    return snapshot
