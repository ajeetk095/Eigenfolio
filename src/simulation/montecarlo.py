"""
Monte Carlo projection of a portfolio's value.

The projection resamples or re-generates *daily portfolio returns* estimated from
history. It is a scenario analysis — a range of plausible paths if the recent past
were representative — not a forecast, and it is labelled that way in the UI.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .models import MC_METHODS, SimulationError

PERCENTILES = (5, 25, 50, 75, 95)
BLOCK = 5            # bootstrap block length (preserves short-term autocorrelation)


def _simulate_log_returns(r: np.ndarray, horizon: int, n_paths: int,
                          method: str, rng: np.random.Generator) -> np.ndarray:
    if method == 'Historical bootstrap':
        if len(r) < BLOCK * 2:
            raise SimulationError('Not enough history to bootstrap from.')
        n_blocks = -(-horizon // BLOCK)
        starts = rng.integers(0, len(r) - BLOCK + 1, size=(n_paths, n_blocks))
        idx = (starts[:, :, None] + np.arange(BLOCK)).reshape(n_paths, -1)[:, :horizon]
        return r[idx]
    mu, sigma = float(r.mean()), float(r.std(ddof=1))
    if method == 'Normal':
        return rng.normal(mu, sigma, size=(n_paths, horizon))
    if method == 'Student-t (fat tails)':
        dof = 5.0
        scale = sigma / np.sqrt(dof / (dof - 2.0))      # match the sample volatility
        return mu + scale * rng.standard_t(dof, size=(n_paths, horizon))
    raise SimulationError(f'Unknown projection method: {method!r}')


def project_portfolio(daily_simple_returns: pd.Series, start_value: float,
                      horizon: int = 126, n_paths: int = 2000,
                      method: str = 'Historical bootstrap', seed: int = 42) -> dict:
    """Simulate ``n_paths`` value paths ``horizon`` trading days ahead.

    Returns a dict with ``bands`` (DataFrame of percentile paths, index = future
    business days incl. the start), ``terminal`` (summary statistics) and
    ``terminal_values`` (array, for histograms).
    """
    if method not in MC_METHODS:
        raise SimulationError(f'Unknown projection method: {method!r}')
    r = np.log1p(daily_simple_returns.dropna().values.astype(float))
    if len(r) < 20:
        raise SimulationError('At least 20 daily observations are needed for a projection.')
    if horizon < 1 or n_paths < 1:
        raise SimulationError('Horizon and number of paths must be positive.')

    rng = np.random.default_rng(seed)
    sims = _simulate_log_returns(r, horizon, n_paths, method, rng)
    log_paths = np.concatenate([np.zeros((n_paths, 1)), np.cumsum(sims, axis=1)], axis=1)
    values = start_value * np.exp(log_paths)                       # (paths, horizon+1)

    last = daily_simple_returns.index[-1]
    future = pd.bdate_range(last, periods=horizon + 1)             # first == last obs
    pct = np.percentile(values, PERCENTILES, axis=0)
    bands = pd.DataFrame(pct.T, index=future, columns=[f'P{p}' for p in PERCENTILES])
    bands['Mean'] = values.mean(axis=0)

    terminal = values[:, -1]
    total_ret = terminal / start_value - 1.0
    running_max = np.maximum.accumulate(values, axis=1)
    max_dd = (values / running_max - 1.0).min(axis=1)
    var95 = float(np.percentile(total_ret, 5))
    tail = total_ret[total_ret <= var95]
    summary = {
        'start_value': float(start_value),
        'horizon_days': int(horizon),
        'paths': int(n_paths),
        'method': method,
        'median_value': float(np.median(terminal)),
        'mean_value': float(terminal.mean()),
        'p5_value': float(np.percentile(terminal, 5)),
        'p95_value': float(np.percentile(terminal, 95)),
        'prob_loss': float((terminal < start_value).mean()),
        'prob_gain_10pct': float((total_ret > 0.10).mean()),
        'var95_return': var95,
        'es95_return': float(tail.mean()) if len(tail) else var95,
        'median_max_drawdown': float(np.median(max_dd)),
        'p5_max_drawdown': float(np.percentile(max_dd, 5)),
    }
    return {'bands': bands, 'terminal': summary, 'terminal_values': terminal}
