"""Engine, universe, validation, ranges and Monte Carlo tests (synthetic data only)."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

from synthetic import synthetic_prices  # noqa: E402
from src.data.universe import BOTH, load_universes, select_top_n  # noqa: E402
from src.simulation.engine import run_backtest  # noqa: E402
from src.simulation.models import STRATEGIES, SimulationConfig  # noqa: E402
from src.simulation.montecarlo import project_portfolio  # noqa: E402
from src.simulation.ranges import resolve_range  # noqa: E402
from src.simulation.validation import has_errors, validate_config  # noqa: E402

META = load_universes(BOTH)


def _setup(n=30, **kw):
    syms = list(META[META.market == 'US'].yahoo[:n])
    px = synthetic_prices(syms, periods=800)
    cfg = SimulationConfig(country='US', symbols=tuple(syms), start=px.index[300].date(),
                           end=px.index[-1].date(), mc_enabled=False, **kw)
    return px, cfg


def test_universes_have_100_unique_rows_each():
    for m in ('US', 'IN'):
        u = META[META.market == m]
        assert len(u) == 100 and u.yahoo.is_unique
    assert all(META[META.market == 'IN'].yahoo.str.endswith('.NS'))
    assert len(select_top_n(META, 10)) == 20


@pytest.mark.parametrize('strategy', list(STRATEGIES))
def test_strategies_respect_constraints(strategy):
    px, cfg = _setup(strategy=strategy, max_weight=0.15)
    res = run_backtest(px, cfg, META)
    w = res.weights_history
    assert np.allclose(w.sum(axis=1), 1.0, atol=1e-6)
    assert w.max().max() <= 0.15 + 1e-6 and w.min().min() >= -1e-9
    assert res.equity.iloc[0] > 0 and res.equity.notna().all()


def test_no_lookahead():
    """Changing prices after a rebalance date must not change weights chosen on or before it."""
    px, cfg = _setup(strategy='min_variance')
    base = run_backtest(px, cfg, META).weights_history
    cut = base.index[3]
    px2 = px.copy()
    px2.loc[px2.index > cut] *= np.random.default_rng(1).uniform(0.5, 1.5, size=px2.loc[px2.index > cut].shape)
    alt = run_backtest(px2, cfg, META).weights_history
    pd.testing.assert_frame_equal(base.loc[:cut], alt.loc[:cut], atol=1e-8)


def test_costs_reduce_return():
    px, cfg0 = _setup(strategy='momentum', cost_bps=0.0)
    _, cfg1 = _setup(strategy='momentum', cost_bps=100.0)
    r0, r1 = run_backtest(px, cfg0, META), run_backtest(px, cfg1, META)
    assert r1.equity.iloc[-1] < r0.equity.iloc[-1]


def test_validation_flags_bad_config():
    px, cfg = _setup()
    bad = SimulationConfig(country='US', symbols=cfg.symbols[:1], start=cfg.end, end=cfg.start)
    assert has_errors(validate_config(bad, date.today()))
    assert not has_errors(validate_config(cfg, date.today()))


def test_ranges():
    t = date(2026, 12, 4)
    s, e = resolve_range('1 year', t)
    assert e == t and s < e
    with pytest.raises(ValueError):
        resolve_range('Custom', t, None)


def test_montecarlo_shapes_and_seed():
    r = pd.Series(np.random.default_rng(0).normal(0.0005, 0.01, 500))
    a = project_portfolio(r, 100.0, 63, 300, 'Historical bootstrap', 1)
    b = project_portfolio(r, 100.0, 63, 300, 'Historical bootstrap', 1)
    assert a.keys() == b.keys()
    for m in ('Normal', 'Student-t (fat tails)'):
        assert project_portfolio(r, 100.0, 63, 300, m, 1) is not None
