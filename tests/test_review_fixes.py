"""Regression tests for the institutional-review fixes (formulas, stats, export safety, strategies)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.models import stats  # noqa: E402
from src.models.risk_metrics import portfolio_log_returns, portfolio_metrics  # noqa: E402
from src.simulation.models import STRATEGIES, SimulationConfig  # noqa: E402
from src.simulation.strategies import compute_weights  # noqa: E402
from src.ui.safe import safe_csv, safe_frame  # noqa: E402


def _rets(n=300, k=5, seed=1, vol=0.01):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(rng.normal(0.0004, vol, (n, k)), columns=[f'S{i}' for i in range(k)])


def test_sortino_uses_rms_shortfall_over_all_days():
    r = _rets(k=1)
    m = portfolio_metrics(np.array([1.0]), r, rf_daily=0.0, rf_annual=0.0)
    x = portfolio_log_returns([1.0], r)
    dd = np.sqrt(np.mean(np.minimum(x, 0) ** 2))
    assert m['Sortino'] == pytest.approx(x.mean() * 252 / (dd * np.sqrt(252)), rel=1e-9)


def test_cvar_is_daily_and_unscaled_with_labelled_legacy_variant():
    r = _rets(k=1, seed=3)
    m = portfolio_metrics(np.array([1.0]), r)
    x = portfolio_log_returns([1.0], r)
    tail = x[x <= np.percentile(x, 5)].mean()
    assert m['CVaR 95%'] == pytest.approx(tail)
    assert m['CVaR 95% (notebook, ann.)'] == pytest.approx(tail * np.sqrt(252))
    assert -0.2 < m['CVaR 95%'] < 0          # a daily loss, not a sqrt(252)-inflated figure


def test_portfolio_return_is_log_of_weighted_simple_return():
    r = _rets(k=3, vol=0.05)
    w = np.array([0.5, 0.3, 0.2])
    expected = np.log1p(np.expm1(r.values) @ w)
    assert np.allclose(portfolio_log_returns(w, r), expected)
    # differs from the naive weighted sum of log returns on volatile data
    assert not np.allclose(portfolio_log_returns(w, r), r.values @ w)


def test_bootstrap_ci_brackets_point_estimate_and_widens_with_less_data():
    x = _rets(k=1, n=500).iloc[:, 0].values
    long = stats.bootstrap_sharpe_ci(x)
    short = stats.bootstrap_sharpe_ci(x[:21])
    assert long['low'] <= long['sharpe'] <= long['high']
    assert (short['high'] - short['low']) > (long['high'] - long['low'])
    assert np.isnan(stats.bootstrap_sharpe_ci(x[:5])['low'])


def test_deflated_sharpe_decreases_with_more_trials():
    x = _rets(k=1, n=400, seed=7).iloc[:, 0].values + 0.0005
    p1, p50 = stats.deflated_sharpe(x, 1), stats.deflated_sharpe(x, 50)
    assert 0 <= p50 <= p1 <= 1


def test_csv_export_neutralises_formula_injection():
    df = pd.DataFrame({'=cmd|calc': ['+SUM(A1)', '@x', '-5', 'ok'], 'n': [1, 2, 3, 4]},
                      index=['=A1', 'b', 'c', 'd'])
    out = safe_frame(df)
    assert out.columns[0].startswith("'=")
    assert list(out.iloc[:, 0]) == ["'+SUM(A1)", "'@x", '-5', 'ok']      # negative number kept as data
    assert out.index[0].startswith("'=")
    assert b"'=cmd" in safe_csv(df)


@pytest.mark.parametrize('name', ['hrp', 'min_cvar', 'max_diversification'])
def test_new_strategies_are_valid_long_only_capped(name):
    assert name in STRATEGIES
    r = _rets(n=260, k=12, seed=5)
    cfg = SimulationConfig(symbols=tuple(r.columns), country='GLOBAL', start=pd.Timestamp('2024-01-01').date(),
                           end=pd.Timestamp('2024-12-31').date(), strategy=name, max_weight=0.2)
    w = compute_weights(r, cfg)
    assert w.sum() == pytest.approx(1.0, abs=1e-6)
    assert (w >= -1e-9).all() and w.max() <= 0.2 + 1e-6
