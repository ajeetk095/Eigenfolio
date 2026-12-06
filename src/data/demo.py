"""Synthetic **demo** market data — for offline use, demos and tests only.

These series are generated, not observed: they exist so the whole application (all 48 venues,
FX conversion, every strategy) can be exercised with no network and no API keys. Every consumer
labels them "Synthetic demo data (not market prices)" and nothing here is ever blended with
real prices. The generator is deterministic per symbol, so the same selection always produces
the same paths regardless of what else is selected.
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd

DEMO_LABEL = 'Synthetic demo data (not market prices)'
CALENDAR_START = '2005-01-03'
_FX_LEVEL = {
    'EURUSD=X': 1.10, 'GBPUSD=X': 1.27, 'AUDUSD=X': 0.66, 'NZDUSD=X': 0.61, 'JPY=X': 150.0, 'INR=X': 83.0,
    'CNY=X': 7.2, 'HKD=X': 7.8, 'KRW=X': 1350.0, 'CAD=X': 1.36, 'CHF=X': 0.88, 'SGD=X': 1.34,
    'BRL=X': 5.0, 'MXN=X': 17.5, 'ZAR=X': 18.5, 'TRY=X': 32.0, 'TWD=X': 32.0, 'ILS=X': 3.7,
    'SAR=X': 3.75, 'IDR=X': 15500.0, 'THB=X': 35.0, 'PLN=X': 4.0, 'MYR=X': 4.6, 'SEK=X': 10.5,
    'NOK=X': 10.6, 'DKK=X': 6.9, 'PHP=X': 56.0, 'CLP=X': 930.0, 'COP=X': 4000.0, 'EGP=X': 48.0,
    'KWD=X': 0.31, 'QAR=X': 3.64, 'AED=X': 3.67,
}


def _seed(*parts: str) -> int:
    return int.from_bytes(hashlib.md5('|'.join(parts).encode(), usedforsecurity=False).digest()[:8], 'big')


def _calendar(end: str) -> pd.DatetimeIndex:
    return pd.bdate_range(CALENDAR_START, pd.Timestamp(end))


def _region(symbol: str) -> str:
    return symbol.rsplit('.', 1)[-1] if '.' in symbol else 'US'


def demo_series(symbol: str, idx: pd.DatetimeIndex) -> pd.Series:
    """One deterministic path on calendar ``idx``."""
    n = len(idx)
    if symbol.endswith('=X'):                                    # FX: slow mean-reverting walk
        rng = np.random.default_rng(_seed('fx', symbol))
        level = _FX_LEVEL.get(symbol, 1.0)
        path = level * np.exp(np.cumsum(rng.normal(0, 0.003, n)) * 0.6)
        return pd.Series(path, index=idx)
    market = np.random.default_rng(_seed('market')).normal(0.00035, 0.0095, n)
    region = np.random.default_rng(_seed('region', _region(symbol))).normal(0.0, 0.006, n)
    rng = np.random.default_rng(_seed('stock', symbol))
    beta = rng.uniform(0.5, 1.5)
    idio = rng.normal(0.00015, 0.011, n) * rng.uniform(0.6, 1.6)
    rets = market * beta + region * rng.uniform(0.3, 1.0) + idio
    start_px = float(rng.uniform(20, 400))
    return pd.Series(start_px * np.exp(np.cumsum(rets)), index=idx)


def fetch_demo_history(tickers: list[str], start: str, end: str, force_refresh: bool = False,
                       chunk_size: int = 40, progress=None) -> dict:
    """Drop-in replacement for ``fetch_price_history_partial`` (same return shape)."""
    tickers = list(dict.fromkeys(tickers))
    if not tickers:
        raise ValueError('No symbols were requested.')
    idx = _calendar(end)
    frame = pd.DataFrame({t: demo_series(t, idx) for t in tickers})
    frame = frame.loc[(frame.index >= pd.Timestamp(start)) & (frame.index <= pd.Timestamp(end))]
    if progress:
        progress(1.0, 'Generated synthetic demo prices.')
    return {'prices': frame, 'failed': [], 'source': DEMO_LABEL,
            'fetched_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}


def fetch_demo_quotes(tickers: list[str], force_refresh: bool = False, ttl: int = 0) -> dict:
    """Synthetic last price / day change in the shape of ``fetch_latest_quotes``."""
    idx = _calendar(date.today().isoformat())
    rows = []
    for t in dict.fromkeys(tickers):
        s = demo_series(t, idx)
        rows.append({'Ticker': t, 'Last Price': float(s.iloc[-1]), 'Prev Close': float(s.iloc[-2]),
                     'Change %': float(s.iloc[-1] / s.iloc[-2] - 1.0) * 100.0})
    return {'quotes': pd.DataFrame(rows), 'failed_tickers': [], 'source': DEMO_LABEL,
            'fetched_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
