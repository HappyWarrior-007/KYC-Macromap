from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import ROOT_DIR, missing_api_keys, settings
from app.routers import macro_map
from app.routers import heatmap

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_missing = missing_api_keys()
if _missing:
    logger.warning(
        "Missing API keys in .env: %s — /api/macro-map will fail until set",
        ", ".join(_missing),
    )

STATIC_DIR = ROOT_DIR / "static"

app = FastAPI(
    title="KYC Macro Map",
    description="Personalized macro impact map powered by Finlight + Claude",
    version="1.0.0",
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins != ["*"] else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(macro_map.router)
app.include_router(heatmap.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
