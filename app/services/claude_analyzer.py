from __future__ import annotations

import json
import logging
from typing import Any

from anthropic import Anthropic

from app.config import get_settings
from app.models import MacroMapResponse, PortfolioInput

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a senior macro strategist for Indian equity investors.
You receive a breaking news trigger, related headlines, live market snapshots, and a user's portfolio.
Produce a personalized "Macro Map" JSON that explains how the event cascades through markets and affects their holdings and watchlist.

Rules:
- Ground analysis in the provided news and market data.
- Use Indian market context (NSE, INR, crude in USD, sector dynamics).
- For every item in portfolio.holdings, output one entry in `holdings` with specific 2-3 sentence impact text.
- For every item in portfolio.watchlist, output one entry in `watchlist_impacts` with the same depth as holdings (not held — analyze how the macro event would affect them if the user were watching or considering a position).
- position_label for watchlist: "Symbol · Watchlist" (no share count unless notes mention it).
- portfolio_summary counts only actual holdings (not watchlist).
- watch_stocks: optional 2-4 other relevant tickers NOT already in holdings or watchlist.
- badge_variant / sentiment must be one of: up, dn, amber, nt
- impact_level for sectors: high, neg, med, low
- page_title should be a short narrative like "West Asia tensions → Crude spike"
- Do NOT invent precise FII crore figures; use qualitative FII narrative only.
- Format currency with ₹ where appropriate.
- Be concise but insightful; this is pre-market morning briefing quality.
- Return ONLY valid JSON matching the schema exactly — no markdown fences."""

RESPONSE_SCHEMA = MacroMapResponse.model_json_schema()


def _build_user_prompt(
    trigger: dict[str, Any],
    related: list[dict[str, Any]],
    market: dict[str, Any],
    portfolio: PortfolioInput,
    macro_driver: str = "all",
) -> str:
    return json.dumps(
        {
            "task": f"Generate MacroMapResponse JSON focusing on the macro driver: {macro_driver}.",
            "json_schema": RESPONSE_SCHEMA,
            "trigger_article": trigger,
            "related_headlines": related[:8],
            "market_snapshot": market,
            "portfolio": portfolio.model_dump(),
            "output_requirements": {
                "macro_driver_focus": macro_driver,
                "holdings_count": len(portfolio.holdings),
                "watchlist_count": len(portfolio.watchlist),
                "include_all_holdings": True,
                "include_all_watchlist_in_watchlist_impacts": True,
                "watchlist_symbols": [w.symbol for w in portfolio.watchlist],
                "watch_stocks": "Only tickers outside holdings and watchlist",
                "cascade_nodes": "6-8 nodes from trigger to sector outcomes",
                "sectors": "6 sector cells",
                "key_watch": "4 follow-up items (events, policy, geopolitics)",
            },
        },
        indent=2,
        default=str,
    )


class ClaudeAnalyzerError(Exception):
    pass


def generate_macro_map(
    trigger: dict[str, Any],
    related: list[dict[str, Any]],
    market: dict[str, Any],
    portfolio: PortfolioInput,
    macro_driver: str = "all",
) -> MacroMapResponse:
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise ClaudeAnalyzerError("ANTHROPIC_API_KEY is not configured")

    client = Anthropic(api_key=settings.anthropic_api_key)
    user_prompt = _build_user_prompt(trigger, related, market, portfolio, macro_driver)

    message = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=8192,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    text_blocks = [b.text for b in message.content if hasattr(b, "text") and b.text]
    if not text_blocks:
        raise ClaudeAnalyzerError("Claude returned empty response")

    raw = text_blocks[0].strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]
        raw = raw.strip()

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("Claude JSON parse failed: %s", raw[:500])
        raise ClaudeAnalyzerError("Claude response was not valid JSON") from exc

    return MacroMapResponse.model_validate(payload)
