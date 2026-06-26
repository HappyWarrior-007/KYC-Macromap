from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.config import ROOT_DIR, missing_api_keys
from app.models import HeatmapResponse
from app.services.heatmap_analyzer import generate_heatmap
from app.services.market import fetch_market_snapshot

logger = logging.getLogger(__name__)
router = APIRouter(tags=["heatmap"])

IST = ZoneInfo("Asia/Kolkata")
STATIC_DIR = ROOT_DIR / "static"


@router.get("/heatmap", response_class=FileResponse, include_in_schema=False)
async def heatmap_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "heatmap.html")


@router.get("/api/heatmap", response_model=HeatmapResponse)
async def get_heatmap() -> HeatmapResponse:
    """Generate macro × sector impact heatmap via Claude."""
    missing = missing_api_keys()
    if missing:
        raise HTTPException(status_code=503, detail=f"Set in .env: {', '.join(missing)}")

    try:
        snapshot = fetch_market_snapshot()
        result = generate_heatmap(snapshot)
        now_ist = datetime.now(IST)
        result.generated_at_ist = (
            now_ist.strftime("%I:%M %p").lstrip("0")
            + now_ist.strftime(" IST · %A %d %B")
        )
        return result
    except ValueError as exc:
        logger.warning("Heatmap build error: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        if exc.__class__.__module__.startswith("anthropic"):
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        logger.exception("Heatmap generation failed")
        raise HTTPException(status_code=500, detail="Failed to generate heatmap") from exc
