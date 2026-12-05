"""Deterministic synthetic market data for offline tests (never used by the app)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def synthetic_prices(symbols: list[str], start: str = '2021-01-04', periods: int = 1100,
                     seed: int = 7, nan_prefix: dict[str, int] | None = None) -> pd.DataFrame:
    """Factor-model price paths on a business-day calendar."""
    rng = np.random.default_rng(seed)
    n = len(symbols)
    idx = pd.bdate_range(start, periods=periods)
    market = rng.normal(0.0004, 0.010, size=(periods, 1))
    beta = rng.uniform(0.5, 1.5, size=(1, n))
    idio = rng.normal(0.0002, 0.012, size=(periods, n)) * rng.uniform(0.6, 1.6, size=(1, n))
    rets = market * beta + idio
    prices = 100 * np.exp(np.cumsum(rets, axis=0))
    df = pd.DataFrame(prices, index=idx, columns=symbols)
    for sym, k in (nan_prefix or {}).items():
        df.loc[df.index[:k], sym] = np.nan
    return df
