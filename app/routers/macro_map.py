from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query

from app.config import missing_api_keys
from app.models import (
    MacroMapBuildRequest,
    MacroMapResponse,
    PortfolioInput,
    TriggerCandidatesResponse,
)
from app.services import finlight
from app.services.claude_analyzer import ClaudeAnalyzerError
from app.services.macro_map_builder import (
    build_macro_map,
    fetch_trigger_candidates,
    load_portfolio,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["macro-map"])


@router.get("/trigger-candidates", response_model=TriggerCandidatesResponse)
async def get_trigger_candidates(
    macro_driver: str = Query(default="oil", description="Macro driver theme to query")
) -> TriggerCandidatesResponse:
    """Top macro headlines from Finlight (newest first) for user selection."""
    return await _candidates_or_raise(macro_driver=macro_driver)


@router.get("/macro-map", response_model=MacroMapResponse)
async def get_macro_map(
    trigger_index: int = Query(
        default=0,
        ge=0,
        le=4,
        description="Index 0–4 into today's top 5 Finlight macro articles",
    ),
    macro_driver: str = Query(default="oil", description="Macro driver theme used"),
) -> MacroMapResponse:
    """Build full personalized macro map for the chosen trigger article."""
    return await _build_or_raise(trigger_index=trigger_index, macro_driver=macro_driver)


@router.post("/macro-map", response_model=MacroMapResponse)
async def post_macro_map(body: MacroMapBuildRequest) -> MacroMapResponse:
    """Build macro map with optional custom portfolio and trigger index."""
    return await _build_or_raise(
        portfolio=body.portfolio,
        trigger_index=body.trigger_index,
        macro_driver=body.macro_driver,
    )


@router.get("/portfolio", response_model=PortfolioInput)
async def get_default_portfolio() -> PortfolioInput:
    return load_portfolio()


async def _candidates_or_raise(macro_driver: str = "oil") -> TriggerCandidatesResponse:
    _require_keys()
    try:
        return await fetch_trigger_candidates(macro_driver=macro_driver)
    except finlight.FinlightError as exc:
        logger.warning("Finlight error: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


async def _build_or_raise(
    portfolio: PortfolioInput | None = None,
    *,
    trigger_index: int = 0,
    macro_driver: str = "oil",
) -> MacroMapResponse:
    _require_keys()
    try:
        return await build_macro_map(portfolio, trigger_index=trigger_index, macro_driver=macro_driver)
    except finlight.FinlightError as exc:
        logger.warning("Finlight error: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ClaudeAnalyzerError as exc:
        logger.warning("Claude error: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        if exc.__class__.__module__.startswith("anthropic"):
            logger.warning("Anthropic API error: %s", exc)
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        logger.exception("Macro map build failed")
        raise HTTPException(status_code=500, detail="Failed to build macro map") from exc


def _require_keys() -> None:
    missing = missing_api_keys()
    if missing:
        raise HTTPException(
            status_code=503,
            detail=f"Set in .env: {', '.join(missing)}",
        )
