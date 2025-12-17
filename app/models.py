from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Tick(Base):
    """
    Raw tick data as ingested from Binance.

    We intentionally keep this narrow; more derived data is computed on demand
    by the analytics layer rather than being pre-materialised.
    """

    __tablename__ = "ticks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(32), index=True, nullable=False)
    ts = Column(DateTime, index=True, nullable=False)
    price = Column(Float, nullable=False)
    qty = Column(Float, nullable=False)

    def __repr__(self) -> str:  # pragma: no cover - convenience only
        return (
            f"Tick(symbol={self.symbol!r}, ts={self.ts!r}, "
            f"price={self.price!r}, qty={self.qty!r})"
        )



