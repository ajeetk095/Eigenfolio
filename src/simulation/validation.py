"""
Validation checks for the simulation, run in two stages:

1. :func:`validate_config` — cheap checks on the controls, before any download.
2. :func:`validate_data`   — checks on the downloaded prices, before running.

Errors block the run; warnings and infos are shown but never hidden.
"""
from __future__ import annotations

import math
from datetime import date

import pandas as pd

from ..data.universe import BOTH
from .models import Issue, SimulationConfig

MIN_ASSETS = 2
MIN_SIM_DAYS = 5
SHORT_SIM_DAYS = 30
MAX_ASSETS = 300          # hard cap: download time and optimiser cost grow quickly beyond this
HEAVY_ASSETS = 120        # above this, optimisation strategies are slow


def has_errors(issues: list[Issue]) -> bool:
    return any(i.level == 'error' for i in issues)


def validate_config(cfg: SimulationConfig, today: date | None = None) -> list[Issue]:
    today = today or date.today()
    out: list[Issue] = []
    n = len(cfg.symbols)

    if n < MIN_ASSETS:
        out.append(Issue('error', f'Select at least {MIN_ASSETS} stocks (currently {n}).'))
    if n > MAX_ASSETS:
        out.append(Issue('error', f'{n} stocks selected; the maximum is {MAX_ASSETS}. '
                                  'Use the sector / Top-N filters to narrow the selection.'))
    elif n > HEAVY_ASSETS and cfg.strategy in ('min_variance', 'max_sharpe', 'cluster_rp'):
        out.append(Issue('warning', f'{n} stocks with an optimising strategy can take a long time; '
                                    'consider fewer stocks or Equal weight / Momentum.'))
    if cfg.start >= cfg.end:
        out.append(Issue('error', 'The start date must be before the end date.'))
    if cfg.start < date(2005, 1, 1):
        out.append(Issue('error', 'Start dates before 2005 are not supported.'))
    if cfg.end > today:
        out.append(Issue('warning', 'The end date is in the future; data is used only up to '
                                    'the latest available trading day.'))
    if not (0.0 <= cfg.rf <= 0.25):
        out.append(Issue('error', 'The risk-free rate must be between 0% and 25%.'))
    if cfg.initial_capital <= 0:
        out.append(Issue('error', 'Initial capital must be positive.'))
    if not (0.0 <= cfg.cost_bps <= 200):
        out.append(Issue('error', 'Transaction costs must be between 0 and 200 bps.'))

    if not (0.0 < cfg.max_weight <= 1.0):
        out.append(Issue('error', 'The maximum weight per stock must be between 0% and 100%.'))
    elif n >= MIN_ASSETS:
        needed = math.ceil(1.0 / cfg.max_weight - 1e-9)
        if n < needed:
            out.append(Issue(
                'error',
                f'A {cfg.max_weight:.0%} cap needs at least {needed} stocks to be fully '
                f'invested, but only {n} are selected. Raise the cap or add stocks.'))
    if cfg.min_weight < 0 or cfg.min_weight >= cfg.max_weight:
        out.append(Issue('error', 'The minimum position size must be below the maximum weight.'))
    if cfg.strategy == 'momentum' and cfg.top_k > n:
        out.append(Issue('error', f'Momentum top-K ({cfg.top_k}) exceeds the {n} selected stocks.'))
    if cfg.strategy == 'cluster_rp' and n >= MIN_ASSETS and cfg.n_clusters >= n:
        out.append(Issue('error', 'The number of clusters must be smaller than the number of stocks.'))
    if cfg.strategy in ('min_variance', 'max_sharpe') and n > cfg.lookback:
        out.append(Issue(
            'warning',
            f'{n} stocks but only {cfg.lookback} observations per estimate: the covariance '
            'matrix is rank-deficient. Keep Ledoit-Wolf denoising on, use a longer lookback, '
            'or select fewer stocks.'))
    if cfg.strategy == 'max_sharpe' and cfg.mu_shrinkage < 0.25:
        out.append(Issue('info', 'Low return shrinkage makes Maximum Sharpe chase noisy past '
                                 'winners; 50% or more is usually more robust.'))

    span_days = (min(cfg.end, today) - cfg.start).days
    if span_days < SHORT_SIM_DAYS and cfg.start < cfg.end:
        out.append(Issue('warning', 'Very short time range: annualised statistics '
                                    '(Sharpe, volatility, CAGR) are extrapolations and unreliable.'))
    if len(cfg.venues) > 1 or cfg.country == BOTH:
        out.append(Issue('info', 'Several markets selected: prices are converted to the base currency '
                                 'at daily FX rates and trading calendars differ; holiday gaps are '
                                 'forward-filled for up to 5 days.'))
    if cfg.mc_enabled and not (100 <= cfg.mc_paths <= 20000):
        out.append(Issue('error', 'Monte Carlo paths must be between 100 and 20,000.'))
    return out


def validate_data(cfg: SimulationConfig, prices: pd.DataFrame, failed: list[str],
                  today: date | None = None) -> list[Issue]:
    today = today or date.today()
    out: list[Issue] = []
    usable = [c for c in prices.columns if prices[c].notna().sum() >= 20]

    if failed:
        shown = ', '.join(failed[:8]) + (f' … (+{len(failed) - 8} more)' if len(failed) > 8 else '')
        out.append(Issue('warning', f'{len(failed)} symbol(s) could not be downloaded and were '
                                    f'excluded (delisted, renamed or temporarily unavailable): {shown}.'))
    if len(usable) < MIN_ASSETS:
        out.append(Issue('error', f'Only {len(usable)} stock(s) have usable price history; at '
                                  f'least {MIN_ASSETS} are required.'))
        return out
    needed = math.ceil(1.0 / cfg.max_weight - 1e-9)
    if len(usable) < needed:
        out.append(Issue('error', f'After excluding unavailable symbols only {len(usable)} stocks '
                                  f'remain, fewer than the {needed} a {cfg.max_weight:.0%} cap needs.'))

    idx = prices.index
    in_window = idx[(idx.date >= cfg.start) & (idx.date <= cfg.end)]
    if len(in_window) < MIN_SIM_DAYS:
        out.append(Issue('error', f'Only {len(in_window)} trading day(s) of data fall inside the '
                                  'selected range; choose a longer range.'))
        return out
    first_pos = idx.get_loc(in_window[0])
    if first_pos < cfg.lookback + 1:
        out.append(Issue(
            'error',
            f'Not enough history before {cfg.start}: the strategy needs {cfg.lookback} trading '
            f'days of lookback but only {max(first_pos - 1, 0)} are available. Choose a later '
            'start date or a shorter lookback window.'))
    last = in_window[-1].date()
    if (min(cfg.end, today) - last).days > 5:
        out.append(Issue('warning', f'The latest price is from {last}, several days before the '
                                    'requested end date — the provider may be lagging.'))
    thin = [c for c in usable if prices[c].loc[:in_window[0]].notna().sum() < cfg.lookback]
    if thin and len(thin) < len(usable):
        out.append(Issue('info', f'{len(thin)} stock(s) have less than {cfg.lookback} days of '
                                 'history at the start (recent listings); they join the '
                                 'portfolio only once enough history exists.'))
    return out
