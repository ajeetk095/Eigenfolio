"""Orchestration: validate → download → validate data → run → result.

Kept free of Streamlit so it can be tested and reused; the page passes a
``progress(fraction, message)`` callback for the progress indicator.
"""
from __future__ import annotations

from datetime import date
from typing import Callable

import pandas as pd

from ..data.loader import DataFetchError, fetch_price_history_partial
from ..data.universe import BENCHMARKS
from .engine import run_backtest
from .models import Issue, SimulationConfig, SimulationError, SimulationResult
from .ranges import history_start
from .validation import has_errors, validate_config, validate_data

Progress = Callable[[float, str], None]


def _scaled(progress: Progress | None, lo: float, hi: float) -> Progress | None:
    if progress is None:
        return None
    return lambda f, msg: progress(lo + (hi - lo) * f, msg)


def fetch_benchmark(key: str, start: str, end: str, force_refresh: bool) -> tuple[pd.Series | None, str]:
    """Benchmark close series and its label; (None, label) when unavailable."""
    label, symbol, fallback = BENCHMARKS[key]
    if not symbol:
        return None, label
    for sym in [symbol, fallback]:
        if not sym:
            continue
        try:
            got = fetch_price_history_partial([sym], start, end, force_refresh=force_refresh)
            return got['prices'][sym], label if sym == symbol else BENCHMARKS['NIFTY50'][0]
        except DataFetchError:
            continue
    return None, label


def run_simulation(cfg: SimulationConfig, meta: pd.DataFrame, force_refresh: bool = False,
                   progress: Progress | None = None,
                   today: date | None = None) -> tuple[SimulationResult, list[Issue]]:
    """Full pipeline. Raises :class:`SimulationError` with a user-facing message."""
    today = today or date.today()
    issues = validate_config(cfg, today)
    if has_errors(issues):
        raise SimulationError(' '.join(i.message for i in issues if i.level == 'error'))

    end = min(cfg.end, today)
    start_dl = history_start(cfg.start, cfg.lookback).isoformat()
    try:
        data = fetch_price_history_partial(list(cfg.symbols), start_dl, end.isoformat(),
                                           force_refresh=force_refresh,
                                           progress=_scaled(progress, 0.0, 0.6))
    except DataFetchError as exc:
        raise SimulationError(str(exc)) from exc

    if progress:
        progress(0.62, 'Downloading benchmark…')
    bench, bench_label = fetch_benchmark(cfg.benchmark, start_dl, end.isoformat(), force_refresh)

    data_issues = validate_data(cfg, data['prices'], data['failed'], today)
    issues += data_issues
    if has_errors(data_issues):
        raise SimulationError(' '.join(i.message for i in data_issues if i.level == 'error'))

    result = run_backtest(data['prices'], cfg, meta, bench, bench_label,
                          progress=_scaled(progress, 0.65, 1.0),
                          fetched_at=data['fetched_at'], source=data['source'])
    result.issues = issues
    for sym in data['failed']:
        result.dropped.setdefault(sym, 'could not be downloaded')
    return result, issues
