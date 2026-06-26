from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

MACRO_DRIVERS = {
    "oil": "category:energy OR \"crude\" OR \"brent\" OR \"oil\"",
    "geopolitics": "category:geopolitics OR \"war\" OR \"conflict\" OR \"tensions\"",
    "commodities": "category:commodities",
    "currency": "category:economy AND (\"rupee\" OR \"forex\" OR \"USD\" OR \"currency\" OR \"exchange rate\")",
}
TRIGGER_QUERY = MACRO_DRIVERS["oil"]


class FinlightError(Exception):
    pass


def _headers() -> dict[str, str]:
    settings = get_settings()
    if not settings.finlight_api_key:
        raise FinlightError("FINLIGHT_API_KEY is not configured")
    return {
        "accept": "application/json",
        "Content-Type": "application/json",
        "X-API-KEY": settings.finlight_api_key,
    }


def _normalize_article(raw: dict[str, Any]) -> dict[str, Any]:
    source = raw.get("source") or raw.get("domain") or ""
    if isinstance(source, dict):
        source = source.get("name") or source.get("domain") or ""

    published = (
        raw.get("publishedAt")
        or raw.get("published_at")
        or raw.get("date")
        or raw.get("createdAt")
    )

    return {
        "title": (raw.get("title") or "").strip(),
        "summary": (raw.get("summary") or raw.get("description") or "").strip(),
        "source": str(source).strip(),
        "url": raw.get("link") or raw.get("url") or "",
        "published_at": published,
        "tickers": raw.get("tickers") or raw.get("symbols") or [],
        "sentiment": raw.get("sentiment"),
        "category": raw.get("category"),
    }


async def fetch_trigger_articles(macro_driver: str = "oil") -> list[dict[str, Any]]:
    """Fetch recent macro-relevant articles via Finlight REST (basic tier)."""
    settings = get_settings()
    to_date = datetime.now(timezone.utc).date()
    from_date = to_date - timedelta(days=3)

    query = MACRO_DRIVERS.get(macro_driver, MACRO_DRIVERS["oil"])

    payload: dict[str, Any] = {
        "query": query,
        "language": "en",
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "order": "DESC",
        "page": 1,
        "pageSize": settings.finlight_page_size,
    }

    url = f"{settings.finlight_base_url.rstrip('/')}/v2/articles"

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, headers=_headers(), json=payload)
        if response.status_code >= 400:
            logger.error("Finlight error %s: %s", response.status_code, response.text[:500])
            raise FinlightError(f"Finlight API returned {response.status_code}")

        data = response.json()

    articles_raw: list[Any] = []
    if isinstance(data, list):
        articles_raw = data
    elif isinstance(data, dict):
        articles_raw = (
            data.get("articles")
            or data.get("data")
            or data.get("results")
            or []
        )

    articles = [_normalize_article(a) for a in articles_raw if isinstance(a, dict)]
    articles = [a for a in articles if a["title"]]
    return articles


def get_top_triggers(
    articles: list[dict[str, Any]],
    *,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    if not articles:
        raise FinlightError("No macro articles returned from Finlight")
    count = limit if limit is not None else get_settings().trigger_candidate_count
    return articles[:count]


def pick_trigger_by_index(
    articles: list[dict[str, Any]],
    index: int,
) -> dict[str, Any]:
    top = get_top_triggers(articles)
    if index < 0 or index >= len(top):
        raise FinlightError(
            f"trigger_index must be between 0 and {len(top) - 1}, got {index}"
        )
    return top[index]


def articles_to_candidates(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    top = get_top_triggers(articles)
    return [
        {
            "index": i,
            "title": a["title"],
            "summary": a["summary"],
            "source": a["source"],
            "published_at": a["published_at"],
            "url": a["url"] or None,
            "category": a.get("category"),
        }
        for i, a in enumerate(top)
    ]


async def fetch_related_articles(
    headline: str,
    *,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Pull a few related headlines for Claude context (keyword from title)."""
    settings = get_settings()
    words = [w for w in headline.replace('"', "").split() if len(w) > 4][:4]
    if not words:
        return []
    query_text = " OR ".join(words[:3])

    to_date = datetime.now(timezone.utc).date()
    from_date = to_date - timedelta(days=5)

    payload: dict[str, Any] = {
        "query": query_text,
        "language": "en",
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "order": "DESC",
        "page": 1,
        "pageSize": limit,
    }

    url = f"{settings.finlight_base_url.rstrip('/')}/v2/articles"
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, headers=_headers(), json=payload)
        if response.status_code >= 400:
            return []
        data = response.json()

    articles_raw: list[Any] = []
    if isinstance(data, list):
        articles_raw = data
    elif isinstance(data, dict):
        articles_raw = data.get("articles") or data.get("data") or []

    return [_normalize_article(a) for a in articles_raw if isinstance(a, dict)]
