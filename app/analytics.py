from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd
from statsmodels.regression.linear_model import OLS
from statsmodels.tools import add_constant
from statsmodels.tsa.stattools import adfuller

from .config import TIMEFRAMES
from .storage import get_recent_ticks


@dataclass
class PairAnalyticsResult:
    spread: pd.Series
    zscore: pd.Series
    hedge_ratio: float
    adf_pvalue: float | None
    corr_rolling: pd.Series
    prices_a: pd.Series
    prices_b: pd.Series
    volume_a: pd.Series
    volume_b: pd.Series

    def to_dict(self) -> Dict:
        def _series_to_dict(series: pd.Series) -> Dict[str, float]:
            # Ensure JSON-serialisable mapping: ISO8601 string keys and float values.
            out: Dict[str, float] = {}
            for ts, val in series.dropna().items():
                try:
                    key = ts.isoformat()
                except AttributeError:
                    # If already a string or not a datetime-like, just cast to str.
                    key = str(ts)
                out[key] = float(val)
            return out

        return {
            "spread": _series_to_dict(self.spread),
            "zscore": _series_to_dict(self.zscore),
            "hedge_ratio": self.hedge_ratio,
            "adf_pvalue": self.adf_pvalue,
            "corr_rolling": _series_to_dict(self.corr_rolling),
            "prices_a": _series_to_dict(self.prices_a),
            "prices_b": _series_to_dict(self.prices_b),
            "volume_a": _series_to_dict(self.volume_a),
            "volume_b": _series_to_dict(self.volume_b),
        }


def _timeframe_rule(name: str) -> str:
    for tf in TIMEFRAMES:
        if tf.name == name:
            return tf.pandas_rule
    raise ValueError(f"Unsupported timeframe {name!r}")


def _ticks_to_frame(symbols: Sequence[str], timeframe: str) -> pd.DataFrame:
    ticks = get_recent_ticks(symbols)
    if not ticks:
        return pd.DataFrame()

    df = pd.DataFrame(
        [
            {
                "symbol": t.symbol,
                "ts": t.ts,
                "price": t.price,
                "qty": t.qty,
            }
            for t in ticks
        ]
    )
    df = df.set_index("ts").sort_index()
    rule = _timeframe_rule(timeframe)

    # For each symbol, resample to OHLCV-like bars.
    frames: List[pd.DataFrame] = []
    for symbol, group in df.groupby("symbol"):
        price_agg = group["price"].resample(rule).last()
        vol_agg = group["qty"].resample(rule).sum()
        tmp = pd.DataFrame(
            {
                f"{symbol}_price": price_agg,
                f"{symbol}_vol": vol_agg,
            }
        )
        frames.append(tmp)

    bars = pd.concat(frames, axis=1).dropna(how="all")
    return bars


def compute_pair_analytics(
    symbol_a: str,
    symbol_b: str,
    timeframe: str = "1m",
    zscore_window: int = 60,
    corr_window: int | None = None,
) -> PairAnalyticsResult | None:
    """
    Compute basic pair analytics between two symbols:

    - Hedge ratio via OLS regression
    - Spread between the pair
    - Z-score of spread
    - ADF test on spread
    - Rolling correlation of prices
    """
    symbols = [symbol_a.upper(), symbol_b.upper()]

    # If no explicit correlation window is provided, tie it to the z-score
    # window but keep it reasonably small so that analytics become available
    # after a short amount of history.
    if corr_window is None:
        corr_window = max(10, min(zscore_window, 30))
    bars = _ticks_to_frame(symbols, timeframe)
    if bars.empty:
        return None

    pa = bars.get(f"{symbols[0]}_price")
    pb = bars.get(f"{symbols[1]}_price")
    va = bars.get(f"{symbols[0]}_vol").fillna(0.0)
    vb = bars.get(f"{symbols[1]}_vol").fillna(0.0)
    if pa is None or pb is None:
        return None

    # Drop any rows where either price is missing.
    df = pd.concat([pa, pb, va, vb], axis=1, keys=["pa", "pb", "va", "vb"]).dropna()
    if len(df) < max(10, zscore_window, corr_window):
        return None

    # Hedge ratio via OLS: pa ~ const + beta * pb
    y = df["pa"]
    x = add_constant(df["pb"])
    model = OLS(y, x, missing="drop").fit()
    hedge_ratio = float(model.params["pb"])

    spread = y - hedge_ratio * df["pb"]
    zscore = (spread - spread.rolling(zscore_window).mean()) / spread.rolling(
        zscore_window
    ).std()

    # ADF test on spread (drop NaNs from zscore window)
    adf_pvalue: float | None
    try:
        adf_res = adfuller(spread.dropna())
        adf_pvalue = float(adf_res[1])
    except Exception:
        adf_pvalue = None

    corr_rolling = df["pa"].rolling(corr_window).corr(df["pb"])

    return PairAnalyticsResult(
        spread=spread,
        zscore=zscore,
        hedge_ratio=hedge_ratio,
        adf_pvalue=adf_pvalue,
        corr_rolling=corr_rolling,
        prices_a=df["pa"],
        prices_b=df["pb"],
        volume_a=df["va"],
        volume_b=df["vb"],
    )


def summarise_pair(result: PairAnalyticsResult | None) -> Dict:
    if result is None or result.spread.empty:
        return {}
    latest_ts = result.spread.index.max()
    latest_spread = float(result.spread.loc[latest_ts])
    latest_z = float(result.zscore.loc[latest_ts]) if not np.isnan(result.zscore.loc[latest_ts]) else None
    latest_corr = (
        float(result.corr_rolling.loc[latest_ts])
        if not np.isnan(result.corr_rolling.loc[latest_ts])
        else None
    )
    return {
        "latest_timestamp": latest_ts.isoformat(),
        "latest_spread": latest_spread,
        "latest_zscore": latest_z,
        "hedge_ratio": result.hedge_ratio,
        "adf_pvalue": result.adf_pvalue,
        "latest_corr": latest_corr,
    }



