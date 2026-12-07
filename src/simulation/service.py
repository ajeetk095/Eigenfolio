"""Orchestration: validate → download → validate data → run → result.

Kept free of Streamlit so it can be tested and reused; the page passes a
``progress(fraction, message)`` callback for the progress indicator.
"""
from __future__ import annotations

from datetime import date, datetime, UTC
from collections.abc import Callable

import pandas as pd

from ..data.loader import DataFetchError, fetch_price_history_partial
from ..data.fx import convert_to_base, resolve_base_currency
from ..data.markets import currency_for_symbol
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


def fetch_benchmark(key: str, start: str, end: str, force_refresh: bool,
                    fetcher=None) -> tuple[pd.Series | None, str]:
    """Benchmark close series and its label; (None, label) when unavailable.

    ``key`` is a legacy key of :data:`BENCHMARKS`, ``'NONE'`` or any Yahoo index symbol.
    """
    fetcher = fetcher or fetch_price_history_partial
    label, symbol, fallback = BENCHMARKS.get(key, (key, key, None))
    if not symbol:
        return None, label
    for sym in [symbol, fallback]:
        if not sym:
            continue
        try:
            got = fetcher([sym], start, end, force_refresh=force_refresh)
            series = got['prices'][sym].dropna()
            if len(series) < 20:
                continue
            series.name = sym
            return series, label if sym == symbol else BENCHMARKS['NIFTY50'][0]
        except (DataFetchError, KeyError):
            continue
    return None, label


def _quote_currency(meta: pd.DataFrame, symbols) -> dict[str, str]:
    """Quote currency per symbol: the universe's own value, else the symbol-suffix default."""
    info = meta.drop_duplicates('yahoo').set_index('yahoo') if len(meta) else meta
    out = {}
    for s in symbols:
        v = info.at[s, 'currency'] if (len(meta) and s in info.index and 'currency' in info.columns) else None
        out[s] = v if isinstance(v, str) and v else currency_for_symbol(s, 'USD')
    return out


def run_simulation(cfg: SimulationConfig, meta: pd.DataFrame, force_refresh: bool = False,
                   progress: Progress | None = None, today: date | None = None,
                   fetcher=None, prices_override: pd.DataFrame | None = None,
                   price_source: str = '', gap_filler=None) -> tuple[SimulationResult, list[Issue]]:
    """Full pipeline. Raises :class:`SimulationError` with a user-facing message.

    ``fetcher`` replaces the price downloader (demo data, tests); ``prices_override`` supplies
    user-uploaded prices that are assumed to be in the base currency already; ``gap_filler`` (e.g.
    :func:`src.data.providers.fill_us_gaps`) is tried once for US symbols the primary source missed.
    """
    today = today or date.today()
    fetcher = fetcher or fetch_price_history_partial
    issues = validate_config(cfg, today)
    if has_errors(issues):
        raise SimulationError(' '.join(i.message for i in issues if i.level == 'error'))

    end = min(cfg.end, today)
    start_dl = history_start(cfg.start, cfg.lookback).isoformat()
    quote_ccy = _quote_currency(meta, cfg.symbols)
    custom = prices_override is not None
    base = resolve_base_currency(cfg.base_currency, quote_ccy.values()) if not custom else (
        cfg.base_currency if cfg.base_currency != 'AUTO' else 'USD')

    if custom:
        have = [s for s in cfg.symbols if s in prices_override.columns]
        prices_override = prices_override.copy()
        prices_override.index = pd.to_datetime(prices_override.index)
        prices_override = prices_override.loc[(prices_override.index >= pd.Timestamp(start_dl))
                                              & (prices_override.index <= pd.Timestamp(end))]
        data = {'prices': prices_override[have], 'failed': [s for s in cfg.symbols if s not in have],
                'fetched_at': datetime.now(UTC).isoformat(timespec='seconds'),
                'source': price_source or 'Custom uploaded prices'}
        if not have:
            raise SimulationError('None of the selected symbols are columns of the uploaded price file.')
    else:
        try:
            data = fetcher(list(cfg.symbols), start_dl, end.isoformat(), force_refresh=force_refresh,
                           progress=_scaled(progress, 0.0, 0.55))
        except DataFetchError as exc:
            raise SimulationError(str(exc)) from exc

    prices, fx_dropped, notes = data['prices'], {}, []
    if gap_filler is not None and not custom and data['failed']:
        try:
            filled, who = gap_filler(list(data['failed']), start_dl, end.isoformat())
        except Exception:  # noqa: BLE001 - an optional source must never break the run
            filled, who = pd.DataFrame(), {}
        if len(filled.columns):
            prices = prices.join(filled, how='outer').sort_index()
            data['failed'] = [s for s in data['failed'] if s not in filled.columns]
            notes.append('Filled from secondary providers (US symbols only): '
                         + ', '.join(f'{k} ({v})' for k, v in who.items()) + '.')
    if not custom:
        if progress:
            progress(0.57, f'Converting prices to {base}…')
        try:
            prices, fx_dropped, fx_notes = convert_to_base(prices, quote_ccy, base, start_dl,
                                                           end.isoformat(), force_refresh, fetcher)
            notes += fx_notes
        except DataFetchError as exc:
            raise SimulationError(str(exc)) from exc
        prices = prices[[c for c in prices.columns if c not in fx_dropped]]

    if progress:
        progress(0.62, 'Downloading benchmark…')
    bench, bench_label = (None, 'None') if custom and cfg.benchmark == 'NONE' else (
        fetch_benchmark(cfg.benchmark, start_dl, end.isoformat(), force_refresh, fetcher)
        if not custom else (None, 'None'))
    if bench is not None and str(getattr(bench, 'name', '')).startswith('^'):
        notes.append('The benchmark is a price index (no dividends) while stock prices are '
                     'dividend-adjusted, so alpha and information ratio are slightly overstated. '
                     'Choose a total-return ETF benchmark to remove this bias.')
    if bench is not None and cfg.benchmark_currency and not custom:
        try:
            conv, _, bn = convert_to_base(bench.to_frame('BENCH'), {'BENCH': cfg.benchmark_currency}, base,
                                          start_dl, end.isoformat(), force_refresh, fetcher)
            bench = conv['BENCH'] if 'BENCH' in conv else None
            notes += bn
        except DataFetchError:
            bench = None
        if bench is None:
            notes.append(f'The benchmark could not be converted to {base} and was left out.')

    failed = list(data['failed']) + list(fx_dropped)
    data_issues = validate_data(cfg, prices, failed, today)
    issues += data_issues
    if has_errors(data_issues):
        raise SimulationError(' '.join(i.message for i in data_issues if i.level == 'error'))

    result = run_backtest(prices, cfg, meta, bench, bench_label,
                          progress=_scaled(progress, 0.65, 1.0),
                          fetched_at=data['fetched_at'], source=data['source'])
    result.issues = issues
    result.base_currency = base
    result.notes = notes
    for sym in data['failed']:
        result.dropped.setdefault(sym, 'could not be downloaded')
    for sym, why in fx_dropped.items():
        result.dropped.setdefault(sym, why)
    return result, issues
