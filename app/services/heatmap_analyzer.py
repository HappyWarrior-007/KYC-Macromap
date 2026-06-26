from __future__ import annotations

import json
import logging
from typing import Any

from anthropic import Anthropic

from app.config import get_settings
from app.models import HeatmapResponse

logger = logging.getLogger(__name__)

SECTORS = [
    "Energy",
    "Banking & Finance",
    "IT & Tech",
    "Auto & EV",
    "Pharma & Healthcare",
    "FMCG & Consumer",
    "Metals & Mining",
    "Infrastructure & Real Estate",
    "Chemicals & Fertilizers",
    "Aviation & Logistics",
    "Telecom & Media",
    "Renewables & Utilities",
]

MACRO_DRIVERS = ["oil", "geopolitics", "commodities", "currency"]

MACRO_DRIVER_LABELS = {
    "oil":         "Oil & Energy prices",
    "geopolitics": "Geopolitical tensions",
    "commodities": "Broad commodity cycle",
    "currency":    "USD/INR & FX rates",
}

HEATMAP_SYSTEM_PROMPT = """You are a senior macro strategist covering Indian equity markets (NSE/BSE).
Your task is to produce a structured impact matrix showing how each macro driver affects each Indian equity sector.

Rules:
- Analyse each combination of macro driver × sector independently.
- Use Indian market context throughout (NSE-listed companies, INR, domestic demand, import/export dynamics).
- score: integer from -2 (strong headwind) to +2 (strong tailwind). 0 = neutral/mixed.
- sentiment: "up" for score +2/+1, "dn" for -2/-1, "amber" for 0 or mixed, "nt" for truly neutral.
- badge_label: short label like "↑ Tailwind", "↓ Headwind", "↕ Mixed", "→ Neutral".
- rationale: one crisp sentence explaining the mechanism (e.g. "Higher crude lifts ONGC realisations but widens OMC losses").
- key_stocks: 2-3 NSE tickers most representative of this impact (comma-separated, e.g. "ONGC · BPCL · OIL").
- Return ONLY valid JSON matching the schema — no markdown fences, no commentary."""

HEATMAP_SCHEMA = HeatmapResponse.model_json_schema()


def generate_heatmap(market_snapshot: dict[str, Any]) -> HeatmapResponse:
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise ValueError("ANTHROPIC_API_KEY is not configured")

    client = Anthropic(api_key=settings.anthropic_api_key)

    user_prompt = json.dumps(
        {
            "task": (
                "Generate a HeatmapResponse JSON covering every combination of "
                f"{len(MACRO_DRIVERS)} macro drivers × {len(SECTORS)} sectors = "
                f"{len(MACRO_DRIVERS) * len(SECTORS)} HeatmapCell objects."
            ),
            "json_schema": HEATMAP_SCHEMA,
            "macro_drivers": [
                {"id": d, "label": MACRO_DRIVER_LABELS[d]} for d in MACRO_DRIVERS
            ],
            "sectors": SECTORS,
            "market_snapshot": market_snapshot,
            "output_requirements": {
                "total_cells": len(MACRO_DRIVERS) * len(SECTORS),
                "cells_per_driver": len(SECTORS),
                "sectors_field": SECTORS,
                "score_range": "integer -2 to +2",
                "sentiment_values": ["up", "dn", "amber", "nt"],
                "IMPORTANT_macro_driver_field": (
                    "Use the driver 'id' string (e.g. 'oil', 'geopolitics', 'commodities', 'currency') "
                    "as the macro_driver value in every cell — NOT the label. "
                    "Allowed values: " + str(MACRO_DRIVERS)
                ),
                "IMPORTANT_key_stocks_format": (
                    "Separate tickers with a plain comma and space, e.g. 'ONGC, RELIANCE, OIL'. "
                    "Do NOT use unicode middle-dot or any special character."
                ),
            },
        },
        indent=2,
        default=str,
        ensure_ascii=True,
    )

    message = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=8192,
        system=HEATMAP_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    text_blocks = [b.text for b in message.content if hasattr(b, "text") and b.text]
    if not text_blocks:
        raise ValueError("Claude returned empty response")

    raw = text_blocks[0].strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]
        raw = raw.strip()

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("Heatmap JSON parse failed: %s", raw[:500])
        raise ValueError("Claude response was not valid JSON") from exc

    return HeatmapResponse.model_validate(payload)
