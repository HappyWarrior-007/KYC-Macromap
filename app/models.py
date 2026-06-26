from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Sentiment = Literal["up", "dn", "amber", "nt"]


class HoldingInput(BaseModel):
    symbol: str
    name: str
    exchange: str = "NSE"
    shares: int
    value_inr: float


class WatchlistEntry(BaseModel):
    symbol: str
    name: str | None = None
    notes: str | None = None


class PortfolioInput(BaseModel):
    holdings: list[HoldingInput]
    watchlist: list[WatchlistEntry] = Field(default_factory=list)

    @field_validator("watchlist", mode="before")
    @classmethod
    def coerce_watchlist(cls, value: list | None) -> list[WatchlistEntry]:
        if not value:
            return []
        normalized: list[WatchlistEntry] = []
        for item in value:
            if isinstance(item, WatchlistEntry):
                normalized.append(item)
            elif isinstance(item, str):
                normalized.append(WatchlistEntry(symbol=item.strip().upper(), name=None))
            elif isinstance(item, dict):
                normalized.append(WatchlistEntry.model_validate(item))
            else:
                raise TypeError(f"Invalid watchlist item: {item!r}")
        return normalized


class TriggerCandidate(BaseModel):
    index: int
    title: str
    summary: str
    source: str = ""
    published_at: str | None = None
    url: str | None = None
    category: str | None = None


class TriggerCandidatesResponse(BaseModel):
    candidates: list[TriggerCandidate]
    query: str
    selected_index: int = 0


class MacroMapBuildRequest(BaseModel):
    portfolio: PortfolioInput | None = None
    trigger_index: int = Field(default=0, ge=0, le=4)
    macro_driver: str = "oil"


class Badge(BaseModel):
    label: str
    variant: Sentiment = "nt"


class TriggerTile(BaseModel):
    category: str
    icon: str = "🌍"
    headline: str
    detail: str
    badges: list[Badge] = Field(default_factory=list)
    source_domains: list[str] = Field(default_factory=list)
    article_url: str | None = None


class GlobalSignal(BaseModel):
    name: str
    subtitle: str
    value: str
    change: str
    sentiment: Sentiment


class HoldingImpact(BaseModel):
    symbol: str
    name: str
    position_label: str
    analysis: str
    badge_label: str
    badge_variant: Sentiment


class WatchStock(BaseModel):
    symbol: str
    name: str
    reason: str
    impact_label: str
    impact_sentiment: Sentiment
    held: bool = False


class KeyWatchItem(BaseModel):
    icon: str
    label: str
    emphasis: str
    sentiment: Sentiment = "nt"


class CascadeNode(BaseModel):
    icon: str
    name: str
    value_label: str
    sentiment: Sentiment


class SectorCell(BaseModel):
    name: str
    impact: str
    stocks: str
    badge_label: str
    impact_level: Literal["high", "neg", "med", "low"]


class PortfolioSummary(BaseModel):
    label: str
    subtitle: str
    positive: int
    pressure: int
    neutral: int
    sentiment: Sentiment = "amber"


class FiiTile(BaseModel):
    value_label: str
    narrative: str
    bar_heights: list[int] = Field(default_factory=lambda: [80, 60, 45, 30, 100])
    sentiment: Sentiment = "dn"


class CurrencyTile(BaseModel):
    from_code: str = "USD"
    from_value: str = "1.00"
    to_code: str = "INR"
    to_value: str
    badge_label: str
    narrative: str
    sentiment: Sentiment = "dn"


class MacroMapMeta(BaseModel):
    page_title: str
    page_subtitle: str
    generated_at_ist: str
    session_label: str = "Live signals"
    selected_trigger_index: int = 0
    selected_trigger_title: str = ""
    selected_macro_driver: str = "oil"


class MacroMapResponse(BaseModel):
    meta: MacroMapMeta
    trigger: TriggerTile
    global_signals: list[GlobalSignal]
    currency: CurrencyTile
    holdings: list[HoldingImpact]
    watchlist_impacts: list[HoldingImpact] = Field(default_factory=list)
    watch_stocks: list[WatchStock]
    key_watch: list[KeyWatchItem]
    cascade: list[CascadeNode]
    sectors: list[SectorCell]
    portfolio_summary: PortfolioSummary
    fii: FiiTile
    disclaimer_sources: str = "Finlight · Market data · Claude analysis"


# ── Heatmap models ────────────────────────────────────────────────────────────

class HeatmapCell(BaseModel):
    macro_driver: str
    sector: str
    score: int = Field(ge=-2, le=2)   # -2 strong headwind … +2 strong tailwind
    sentiment: Sentiment
    badge_label: str                   # e.g. "↑ Tailwind" or "↓ Headwind"
    rationale: str                     # 1-sentence mechanism
    key_stocks: str                    # comma/·-sep NSE tickers


class HeatmapResponse(BaseModel):
    cells: list[HeatmapCell]
    sectors: list[str]                 # ordered sector names used as column headers
    generated_at_ist: str = ""
    disclaimer: str = "Claude analysis · Not investment advice"
