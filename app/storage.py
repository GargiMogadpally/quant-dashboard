from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Sequence

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from .config import DEFAULT_LOOKBACK_MINUTES, SQLALCHEMY_DATABASE_URL
from .models import Base, Tick

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,  # keep attributes accessible after session closes
    future=True,
)


def init_db() -> None:
    """Create tables if they don't already exist."""
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_session() -> Iterable[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def store_tick(symbol: str, ts_ms: int, price: float, qty: float) -> None:
    """
    Persist a single tick.

    :param symbol: Binance symbol, e.g. "btcusdt" (we store as upper-case).
    :param ts_ms: Event time in milliseconds since epoch.
    """
    ts = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc)
    tick = Tick(symbol=symbol.upper(), ts=ts, price=price, qty=qty)
    with get_session() as session:
        session.add(tick)


def get_recent_ticks(
    symbols: Sequence[str],
    lookback_minutes: int | None = None,
) -> List[Tick]:
    """Fetch recent ticks for the given symbols."""
    if lookback_minutes is None:
        lookback_minutes = DEFAULT_LOOKBACK_MINUTES

    now = datetime.now(timezone.utc)
    since = now - timedelta(minutes=lookback_minutes)

    symbols_upper = [s.upper() for s in symbols]

    with get_session() as session:
        stmt = (
            select(Tick)
            .where(Tick.symbol.in_(symbols_upper))
            .where(Tick.ts >= since)
            .order_by(Tick.ts.asc())
        )
        result = session.execute(stmt).scalars().all()
    return result



