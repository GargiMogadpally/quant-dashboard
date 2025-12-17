from __future__ import annotations

import asyncio
import json
import logging
from typing import Iterable, List

import websockets

from .config import BINANCE_WS_URL, DEFAULT_SYMBOLS
from .storage import store_tick

logger = logging.getLogger(__name__)


class BinanceIngestionService:
    """
    Simple Binance WebSocket ingestion loop.

    The service subscribes to trade streams for a configurable list of symbols
    and writes incoming ticks to the storage layer.
    """

    def __init__(self, symbols: Iterable[str] | None = None) -> None:
        self.symbols: List[str] = [s.lower() for s in (symbols or DEFAULT_SYMBOLS)]
        self._task: asyncio.Task | None = None
        self._stopping = asyncio.Event()

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stopping.clear()
        self._task = asyncio.create_task(self._run(), name="binance-ingestion")

    async def stop(self) -> None:
        self._stopping.set()
        if self._task:
            await self._task

    async def _run(self) -> None:
        stream_names = [f"{symbol}@trade" for symbol in self.symbols]

        subscribe_payload = {
            "method": "SUBSCRIBE",
            "params": stream_names,
            "id": 1,
        }

        backoff = 1.0
        while not self._stopping.is_set():
            try:
                logger.info("Connecting to Binance WebSocket for symbols %s", self.symbols)
                async with websockets.connect(BINANCE_WS_URL, ping_interval=20) as ws:
                    await ws.send(json.dumps(subscribe_payload))
                    backoff = 1.0  # reset backoff on successful connection
                    async for raw_msg in ws:
                        if self._stopping.is_set():
                            break
                        try:
                            msg = json.loads(raw_msg)
                        except json.JSONDecodeError:
                            logger.warning("Failed to decode message: %s", raw_msg)
                            continue

                        # Trade payload reference:
                        # https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#trade-streams
                        if "e" in msg and msg.get("e") == "trade":
                            self._handle_trade(msg)
                        elif "data" in msg and isinstance(msg["data"], dict):
                            data = msg["data"]
                            if data.get("e") == "trade":
                                self._handle_trade(data)
            except Exception as exc:
                logger.exception("WebSocket ingestion error: %s", exc)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30.0)

    def _handle_trade(self, data: dict) -> None:
        symbol = data.get("s", "").lower()
        event_time = data.get("E")  # event time in ms
        price = float(data.get("p", 0.0))
        qty = float(data.get("q", 0.0))

        if not symbol or event_time is None:
            return

        try:
            store_tick(symbol=symbol, ts_ms=event_time, price=price, qty=qty)
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Failed to store tick for %s: %s", symbol, exc)



