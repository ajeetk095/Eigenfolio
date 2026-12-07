"""
Portfolio construction strategies for the live market simulation.

All strategies are long-only, fully invested and honour a per-stock weight cap.
They only ever see a trailing window of returns that ends *before* the day the
weights take effect (the engine guarantees there is no look-ahead).

Optimisation uses CVXPY (convex QP) when available — it solves a 100-stock
problem in milliseconds — and falls back to SciPy SLSQP otherwise.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from ..config import TRADING_DAYS
from ..log import get_logger
from ..models.clustering import cluster_portfolio
from ..models.optimization import enforce_cap_iterative
from .models import SimulationConfig, SimulationError, STRATEGIES

log = get_logger('strategies')
_RIDGE = 1e-8


# ------------------------------------------------------------ estimation ----
def estimate_moments(window: pd.DataFrame, denoise: bool,
                     mu_shrinkage: float) -> tuple[np.ndarray, np.ndarray]:
    """Annualised expected returns and covariance from a trailing log-return window."""
    x = window.values
    mu_hist = x.mean(axis=0) * TRADING_DAYS
    mu = (1.0 - mu_shrinkage) * mu_hist + mu_shrinkage * mu_hist.mean()
    if denoise:
        from sklearn.covariance import LedoitWolf
        cov = LedoitWolf().fit(x).covariance_ * TRADING_DAYS
    else:
        cov = np.cov(x, rowvar=False) * TRADING_DAYS
    cov = np.atleast_2d(cov)
    cov = (cov + cov.T) / 2.0
    cov = cov + np.eye(len(cov)) * _RIDGE * max(float(np.trace(cov)) / len(cov), 1e-12)
    return mu, cov


# ------------------------------------------------------------ optimisers ----
def _solve_cvxpy(problem, variable) -> np.ndarray | None:
    try:
        problem.solve()
    except Exception as exc:  # noqa: BLE001 - solver availability / numerical failure
        log.warning('cvxpy solve failed: %s', exc)
        return None
    if problem.status not in ('optimal', 'optimal_inaccurate') or variable.value is None:
        return None
    return np.asarray(variable.value, dtype=float).ravel()


def min_variance_weights(cov: np.ndarray, cap: float) -> np.ndarray:
    n = len(cov)
    try:
        import cvxpy as cp
        w = cp.Variable(n)
        prob = cp.Problem(cp.Minimize(cp.quad_form(w, cp.psd_wrap(cov))),
                          [cp.sum(w) == 1, w >= 0, w <= cap])
        out = _solve_cvxpy(prob, w)
        if out is not None:
            return out
    except ImportError:
        pass
    from scipy.optimize import minimize
    res = minimize(lambda v: v @ cov @ v, np.full(n, 1.0 / n),
                   jac=lambda v: 2 * cov @ v, bounds=[(0, cap)] * n,
                   constraints=[{'type': 'eq', 'fun': lambda v: v.sum() - 1.0}],
                   method='SLSQP', options={'maxiter': 500, 'ftol': 1e-10})
    return res.x


def max_sharpe_weights(mu: np.ndarray, cov: np.ndarray, cap: float, rf: float) -> np.ndarray:
    """Maximum-Sharpe weights; falls back to minimum variance if no asset beats ``rf``.

    Uses the standard convex reformulation (Cornuejols & Tutuncu): minimise y'Σy
    subject to (μ-rf)'y = 1, y >= 0, y <= cap·κ, Σy = κ, then w = y/κ.
    """
    excess = mu - rf
    n = len(mu)
    if not (excess > 0).any():
        return min_variance_weights(cov, cap)
    try:
        import cvxpy as cp
        y, kappa = cp.Variable(n), cp.Variable()
        prob = cp.Problem(cp.Minimize(cp.quad_form(y, cp.psd_wrap(cov))),
                          [excess @ y == 1, cp.sum(y) == kappa, y >= 0,
                           y <= cap * kappa, kappa >= 0])
        out = _solve_cvxpy(prob, y)
        if out is not None and kappa.value and kappa.value > 1e-9:
            return out / float(kappa.value)
    except ImportError:
        pass
    from scipy.optimize import minimize

    def neg_sharpe(v):
        return -(v @ excess) / math.sqrt(max(v @ cov @ v, 1e-12))
    res = minimize(neg_sharpe, np.full(n, 1.0 / n), bounds=[(0, cap)] * n,
                   constraints=[{'type': 'eq', 'fun': lambda v: v.sum() - 1.0}],
                   method='SLSQP', options={'maxiter': 500, 'ftol': 1e-10})
    return res.x


def hrp_weights(window: pd.DataFrame) -> np.ndarray:
    """Hierarchical Risk Parity (Lopez de Prado 2016): quasi-diagonalise, recursive bisection."""
    from scipy.cluster.hierarchy import leaves_list, linkage
    from scipy.spatial.distance import squareform
    cov = np.cov(window.values, rowvar=False)
    sd = np.sqrt(np.diag(cov))
    corr = np.clip(cov / np.outer(sd, sd), -1.0, 1.0)
    dist = np.sqrt(np.clip((1.0 - corr) / 2.0, 0.0, None))
    np.fill_diagonal(dist, 0.0)
    order = list(leaves_list(linkage(squareform(dist, checks=False), method='single')))

    def cluster_var(idx):
        c = cov[np.ix_(idx, idx)]
        ivp = 1.0 / np.diag(c)
        ivp /= ivp.sum()
        return float(ivp @ c @ ivp)

    w = pd.Series(1.0, index=order)
    items = [order]
    while items:
        items = [h[i:j] for h in items if len(h) > 1
                 for i, j in ((0, len(h) // 2), (len(h) // 2, len(h)))]
        for k in range(0, len(items), 2):
            left, right = items[k], items[k + 1]
            vl, vr = cluster_var(left), cluster_var(right)
            alpha = 1.0 - vl / (vl + vr)
            w[left] *= alpha
            w[right] *= 1.0 - alpha
    out = np.zeros(cov.shape[0])
    out[w.index.values] = w.values
    return out


def min_cvar_weights(window: pd.DataFrame, cap: float, alpha: float = 0.05) -> np.ndarray:
    """Minimum historical CVaR (Rockafellar-Uryasev LP); falls back to min variance."""
    n = window.shape[1]
    try:
        import cvxpy as cp
        r = np.expm1(window.values)
        w, z, t = cp.Variable(n), cp.Variable(len(r)), cp.Variable()
        prob = cp.Problem(
            cp.Minimize(t + cp.sum(z) / (alpha * len(r))),
            [z >= 0, z >= -r @ w - t, cp.sum(w) == 1, w >= 0, w <= cap])
        out = _solve_cvxpy(prob, w)
        if out is not None:
            return out
    except ImportError:
        pass
    log.warning('min_cvar solver unavailable; using minimum variance instead')
    return min_variance_weights(np.cov(window.values, rowvar=False) * TRADING_DAYS, cap)


def max_diversification_weights(cov: np.ndarray, cap: float) -> np.ndarray:
    """Maximise (w'sigma)/sqrt(w'Cw) with SLSQP, long-only and capped."""
    from scipy.optimize import minimize
    n = len(cov)
    sig = np.sqrt(np.diag(cov))
    res = minimize(lambda v: -(v @ sig) / math.sqrt(max(v @ cov @ v, 1e-12)),
                   np.full(n, 1.0 / n), bounds=[(0, cap)] * n,
                   constraints=[{'type': 'eq', 'fun': lambda v: v.sum() - 1.0}],
                   method='SLSQP', options={'maxiter': 500, 'ftol': 1e-10})
    if not res.success:
        log.warning('max_diversification SLSQP did not converge (%s)', res.message)
    return res.x


# ----------------------------------------------------------- post-process ---
def finalize_weights(w: np.ndarray, cap: float, min_weight: float = 0.0) -> np.ndarray:
    """Clean a raw weight vector: long-only, optional minimum size, cap, sum to 1."""
    w = np.clip(np.nan_to_num(np.asarray(w, dtype=float)), 0.0, None)
    if w.sum() <= 0:
        w = np.full(len(w), 1.0 / len(w))
    w = w / w.sum()
    if min_weight > 0:
        keep = w >= min_weight
        # only prune when enough names remain for the cap to stay feasible
        if keep.any() and keep.sum() * cap >= 1.0 - 1e-9:
            w = np.where(keep, w, 0.0)
            w = w / w.sum()
    return enforce_cap_iterative(w, cap)


# ------------------------------------------------------------ strategies ----
def _clean_window(window: pd.DataFrame) -> pd.DataFrame:
    """Drop constant (zero-variance) series, which break correlation-based maths."""
    return window.loc[:, window.std() > 1e-12]


def compute_weights(window: pd.DataFrame, cfg: SimulationConfig) -> pd.Series:
    """Target weights for the assets in ``window`` (columns), summing to 1."""
    if cfg.strategy not in STRATEGIES:
        raise SimulationError(f'Unknown strategy: {cfg.strategy!r}')
    cols = list(window.columns)
    if len(cols) < 2:
        raise SimulationError('At least two stocks with complete history are needed.')
    cap = max(cfg.max_weight, 1.0 / len(cols))      # keep the problem feasible

    clean = _clean_window(window)
    if len(clean.columns) < 2:
        raw = pd.Series(1.0 / len(cols), index=cols)
        return pd.Series(finalize_weights(raw.values, cap, cfg.min_weight), index=cols)

    s = cfg.strategy
    if s == 'equal_weight':
        raw = pd.Series(1.0, index=cols)
    elif s == 'inverse_vol':
        vol = window.std().replace(0, np.nan)
        raw = (1.0 / vol).fillna(0.0)
    elif s == 'momentum':
        w = window
        lagged = w.iloc[:-21] if len(w) >= 84 else w
        score = lagged.sum()
        k = int(min(max(cfg.top_k, math.ceil(1.0 / cap)), len(cols)))
        raw = pd.Series(0.0, index=cols)
        raw[score.nlargest(k).index] = 1.0
    elif s in ('hrp', 'min_cvar'):
        vals = hrp_weights(clean) if s == 'hrp' else min_cvar_weights(clean, cap)
        raw = pd.Series(0.0, index=cols)
        raw[list(clean.columns)] = vals
    elif s == 'max_diversification':
        _, cov = estimate_moments(clean, cfg.denoise, cfg.mu_shrinkage)
        raw = pd.Series(0.0, index=cols)
        raw[list(clean.columns)] = max_diversification_weights(cov, cap)
    elif s == 'cluster_rp':
        k = int(max(2, min(cfg.n_clusters, len(clean.columns) - 1)))
        res = cluster_portfolio(clean, list(clean.columns), n_clusters=k)
        raw = pd.Series(0.0, index=cols)
        raw[list(clean.columns)] = res['weights']
    else:                                            # min_variance / max_sharpe
        mu, cov = estimate_moments(clean, cfg.denoise, cfg.mu_shrinkage)
        if s == 'min_variance':
            vals = min_variance_weights(cov, cap)
        else:
            vals = max_sharpe_weights(mu, cov, cap, cfg.rf)
        raw = pd.Series(0.0, index=cols)
        raw[list(clean.columns)] = vals

    return pd.Series(finalize_weights(raw.values, cap, cfg.min_weight), index=cols)
