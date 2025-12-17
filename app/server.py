from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from starlette.middleware.wsgi import WSGIMiddleware

from .analytics import compute_pair_analytics, summarise_pair
from .config import DEFAULT_SYMBOLS, TIMEFRAMES
from .dash_app import create_dash_app
from .ingestion import BinanceIngestionService
from .storage import init_db

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    app = FastAPI(title="Quant Pair Analytics Backend")

    # CORS so that alternative frontends can be plugged in if desired.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Initialise DB schema.
    init_db()

    ingestion_service = BinanceIngestionService()

    @app.on_event("startup")
    async def on_startup() -> None:  # pragma: no cover - side-effectful
        logger.info("Starting Binance ingestion service...")
        await ingestion_service.start()

    @app.on_event("shutdown")
    async def on_shutdown() -> None:  # pragma: no cover - side-effectful
        logger.info("Stopping Binance ingestion service...")
        await ingestion_service.stop()

    @app.get("/")
    async def root() -> RedirectResponse:
        """Redirect root to the Dash dashboard."""
        return RedirectResponse(url="/dash/")

    @app.get("/api/symbols")
    async def get_symbols() -> Dict[str, List[str]]:
        return {"symbols": [s.upper() for s in DEFAULT_SYMBOLS]}

    @app.get("/api/timeframes")
    async def get_timeframes() -> Dict[str, List[str]]:
        return {"timeframes": [tf.name for tf in TIMEFRAMES]}

    @app.get("/api/pair-analytics")
    async def api_pair_analytics(
        symbol_a: str,
        symbol_b: str,
        timeframe: str = "1m",
        z_window: int = 60,
        corr_window: int = 60,
    ) -> Dict[str, Any]:
        """
        JSON API mirror of the analytics used by the dashboard.
        This allows alternative frontends (e.g. JS/React) to integrate easily.
        """
        result = compute_pair_analytics(symbol_a, symbol_b, timeframe, z_window, corr_window)
        if result is None:
            return {"has_data": False}
        return {
            "has_data": True,
            "series": result.to_dict(),
            "summary": summarise_pair(result),
        }

    # Mount Dash under /dash
    dash_app = create_dash_app(requests_pathname_prefix="/dash/")
    app.mount("/dash", WSGIMiddleware(dash_app.server))

    return app



