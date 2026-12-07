"""Export safety: neutralise spreadsheet formula injection in downloaded CSVs."""
from __future__ import annotations

import pandas as pd

_TRIGGERS = ('=', '+', '-', '@', '\t', '\r')


def _cell(v):
    if isinstance(v, str) and v.startswith(_TRIGGERS):
        # a bare negative number is data, not a formula
        try:
            float(v)
            return v
        except ValueError:
            return "'" + v
    return v


def safe_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Copy of ``df`` whose text cells, column names and index labels cannot execute as formulas."""
    out = df.copy()
    out.columns = [_cell(c) if isinstance(c, str) else c for c in out.columns]
    if pd.api.types.is_object_dtype(out.index) or pd.api.types.is_string_dtype(out.index):
        out.index = [_cell(i) for i in out.index]
    for c in out.columns:
        if pd.api.types.is_object_dtype(out[c]) or pd.api.types.is_string_dtype(out[c]):
            out[c] = out[c].map(_cell)
    return out


def safe_csv(df: pd.DataFrame, index: bool = True) -> bytes:
    return safe_frame(df).to_csv(index=index).encode('utf-8')
