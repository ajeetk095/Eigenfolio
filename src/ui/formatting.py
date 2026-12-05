"""Number formatting shared across pages."""
from __future__ import annotations

import math

import pandas as pd

PERCENT_METRICS = {'Ann. Return', 'Ann. Vol', 'Max Drawdown', 'CVaR 95%', 'Total return', 'CAGR',
                   'Daily VaR 95%', 'Daily ES 95%', 'Best day', 'Worst day', 'Win rate (days)',
                   'Tracking error', 'Alpha (ann.)', 'Avg turnover / rebalance'}
RATIO_METRICS = {'Sharpe', 'Sortino', 'Calmar', 'Beta', 'Information ratio',
                 'Correlation to benchmark', 'Up capture', 'Down capture', 'Avg effective N',
                 'Avg holdings'}


def pct(x, digits: int = 2) -> str:
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:.{digits}%}'


def num(x, digits: int = 2) -> str:
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:,.{digits}f}'


def money(x, symbol: str = '') -> str:
    return '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{symbol}{x:,.0f}'


def format_metric(name: str, value, symbol: str = '') -> str:
    if name in PERCENT_METRICS:
        return pct(value)
    if name in ('Final value', 'Total costs paid'):
        return money(value, symbol)
    if name in RATIO_METRICS:
        return num(value)
    if isinstance(value, (int,)) or name in ('Trading days', 'Rebalances'):
        return f'{int(value):,}'
    return num(value)


def metrics_frame(columns: dict[str, dict], symbol: str = '') -> pd.DataFrame:
    """Format one or more metric dicts into a display table (strings)."""
    names = list(next(iter(columns.values())).keys())
    return pd.DataFrame(
        {col: [format_metric(n, m.get(n), symbol) if n in m else '—' for n in names]
         for col, m in columns.items()}, index=names)
