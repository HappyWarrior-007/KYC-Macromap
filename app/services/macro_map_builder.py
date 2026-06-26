from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.models import MacroMapResponse, PortfolioInput, TriggerCandidatesResponse
from app.services import finlight, market
from app.services.claude_analyzer import ClaudeAnalyzerError, generate_macro_map

logger = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")


def load_portfolio(path: Path | None = None) -> PortfolioInput:
    portfolio_path = path or get_settings().portfolio_path
    with open(portfolio_path, encoding="utf-8") as f:
        data = json.load(f)
    return PortfolioInput.model_validate(data)


async def fetch_trigger_candidates(macro_driver: str = "oil") -> TriggerCandidatesResponse:
    articles = await finlight.fetch_trigger_articles(macro_driver)
    candidates = finlight.articles_to_candidates(articles)
    return TriggerCandidatesResponse(
        candidates=candidates,
        query=finlight.MACRO_DRIVERS.get(macro_driver, finlight.TRIGGER_QUERY),
        selected_index=0,
    )


async def build_macro_map(
    portfolio: PortfolioInput | None = None,
    *,
    trigger_index: int = 0,
    macro_driver: str = "oil",
) -> MacroMapResponse:
    portfolio = portfolio or load_portfolio()

    articles = await finlight.fetch_trigger_articles(macro_driver)
    top_count = min(len(articles), get_settings().trigger_candidate_count)
    if trigger_index < 0 or trigger_index >= top_count:
        raise ValueError(f"trigger_index must be between 0 and {top_count - 1}")

    trigger = finlight.pick_trigger_by_index(articles, trigger_index)
    related = await finlight.fetch_related_articles(trigger["title"])

    snapshot = market.fetch_market_snapshot()

    macro_map = generate_macro_map(trigger, related, snapshot, portfolio, macro_driver)

    now_ist = datetime.now(IST)
    time_str = now_ist.strftime("%I:%M %p").lstrip("0")
    macro_map.meta.generated_at_ist = (
        f"{time_str} IST · {now_ist.strftime('%A %d %B')}"
    )
    macro_map.meta.selected_trigger_index = trigger_index
    macro_map.meta.selected_trigger_title = trigger["title"]
    macro_map.meta.selected_macro_driver = macro_driver

    return macro_map
