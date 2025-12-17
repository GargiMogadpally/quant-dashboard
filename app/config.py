from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class Timeframe:
    name: str          # e.g. "1s", "1m", "5m"
    pandas_rule: str   # e.g. "1S", "1T", "5T"


BINANCE_WS_URL = "wss://stream.binance.com:9443/ws"

# Default symbols to subscribe to. UI can still filter among these.
DEFAULT_SYMBOLS: List[str] = [
    "btcusdt",
    "ethusdt",
    "bnbusdt",
    "xrpusdt",
]

TIMEFRAMES: List[Timeframe] = [
    Timeframe("1s", "1S"),
    Timeframe("1m", "1T"),
    Timeframe("5m", "5T"),
]

SQLALCHEMY_DATABASE_URL = "sqlite:///./ticks.db"

# How many minutes of history to query for most analytics endpoints.
DEFAULT_LOOKBACK_MINUTES = 120


