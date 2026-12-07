"""Statistical honesty for backtests: bootstrap confidence intervals and the deflated Sharpe ratio."""
from __future__ import annotations

import math

import numpy as np
from scipy.stats import kurtosis, norm, skew

from ..config import RF_DAILY, TRADING_DAYS


def sharpe(r: np.ndarray, rf_daily: float = RF_DAILY) -> float:
    e = np.asarray(r, dtype=float) - rf_daily
    sd = e.std()
    return float(e.mean() / sd * math.sqrt(TRADING_DAYS)) if sd > 0 else 0.0


def bootstrap_sharpe_ci(r, rf_daily: float = RF_DAILY, n_boot: int = 2000, block: int = 5,
                        level: float = 0.95, seed: int = 42) -> dict:
    """Circular block-bootstrap CI of the annualised Sharpe (keeps short-range autocorrelation)."""
    x = np.asarray(r, dtype=float)
    n = len(x)
    if n < 10:
        return {'sharpe': sharpe(x, rf_daily), 'low': float('nan'), 'high': float('nan'), 'n': n}
    rng = np.random.default_rng(seed)
    b = max(1, min(block, n))
    n_blocks = math.ceil(n / b)
    starts = rng.integers(0, n, size=(n_boot, n_blocks))
    idx = (starts[:, :, None] + np.arange(b)[None, None, :]) % n
    samples = x[idx.reshape(n_boot, -1)[:, :n]] - rf_daily
    sd = samples.std(axis=1)
    sh = np.where(sd > 0, samples.mean(axis=1) / np.where(sd > 0, sd, 1) * math.sqrt(TRADING_DAYS), 0.0)
    lo, hi = np.quantile(sh, [(1 - level) / 2, 1 - (1 - level) / 2])
    return {'sharpe': sharpe(x, rf_daily), 'low': float(lo), 'high': float(hi), 'n': n}


def deflated_sharpe(r, n_trials: int, rf_daily: float = RF_DAILY) -> float:
    """Probability the true Sharpe is > 0 after correcting for selecting the best of ``n_trials``
    (Bailey & Lopez de Prado 2014), with skew/kurtosis adjustment. Returns a probability in [0, 1]."""
    x = np.asarray(r, dtype=float) - rf_daily
    n = len(x)
    if n < 10 or x.std() == 0:
        return float('nan')
    sr = x.mean() / x.std()                       # per-period Sharpe
    g3, g4 = float(skew(x)), float(kurtosis(x, fisher=False))
    n_trials = max(int(n_trials), 1)
    emc = 0.5772156649
    sr0 = 0.0 if n_trials == 1 else math.sqrt(1.0 / n) * (
        (1 - emc) * norm.ppf(1 - 1.0 / n_trials) + emc * norm.ppf(1 - 1.0 / (n_trials * math.e)))
    denom = math.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-12))
    return float(norm.cdf((sr - sr0) * math.sqrt(n - 1) / denom))
