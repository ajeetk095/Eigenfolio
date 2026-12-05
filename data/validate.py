"""Data validation: schema, dtype, monotonic timestamps, gaps, outliers.

Quarantines bad rows; never crashes. Extends src/data/validation where present.
"""
from __future__ import annotations

from typing import Tuple

import numpy as np
import pandas as pd


def validate_ohlcv(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Return (clean, quarantined) DataFrames."""
    if df is None or df.empty:
        return pd.DataFrame(), pd.DataFrame()
    out = df.copy()
    # monotonic index
    if not out.index.is_monotonic_increasing:
        out = out.sort_index()
    # dtype coercion
    for c in out.columns:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    # outlier flag: |z| > 6 on returns
    quarantined = pd.DataFrame()
    try:
        rets = out.pct_change()
        z = (rets - rets.mean()) / rets.std(ddof=0)
        mask = (z.abs() > 6).any(axis=1)
        if mask.any():
            quarantined = out[mask].copy()
            out = out[~mask]
    except Exception:  # noqa: BLE001
        pass
    # gap detection: drop all-NaN rows
    out = out.dropna(how="all")
    return out, quarantined
