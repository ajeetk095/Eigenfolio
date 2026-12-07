"""
Walk-forward portfolio simulation on market prices.

How a run works
---------------
* Rebalance dates are every ``step`` trading days from the first day of the
  selected range.
* At each rebalance the strategy sees only the trailing ``lookback`` days of
  returns that end the day *before* the weights take effect — no look-ahead.
* Between rebalances positions drift with prices (buy-and-hold). At each
  rebalance a proportional transaction cost is charged on the traded notional.
* Stocks with an incomplete lookback window (recent listings, long gaps) are
  simply not eligible at that date.

Caveat shown in the UI: the universe is *today's* constituent list, so results
carry survivorship bias and are optimistic compared with real-time investing.
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from ..config import TRADING_DAYS
from ..models.risk_metrics import daily_var_es, portfolio_metrics
from .models import SimulationConfig, SimulationError, SimulationResult
from .montecarlo import project_portfolio
from .strategies import compute_weights

Progress = Callable[[float, str], None]
FFILL_LIMIT = 5


# ------------------------------------------------------------- preparation --
def prepare_prices(prices: pd.DataFrame, symbols: tuple[str, ...] | list[str],
                   min_obs: int = 20) -> tuple[pd.DataFrame, dict[str, str]]:
    """Order, forward-fill short gaps and drop unusable columns (with reasons)."""
    prices = prices.sort_index()
    prices = prices[~prices.index.duplicated(keep='last')]
    dropped: dict[str, str] = {}
    keep = []
    for s in symbols:
        if s not in prices.columns:
            dropped[s] = 'no data returned by the provider'
        elif prices[s].notna().sum() < min_obs:
            dropped[s] = f'fewer than {min_obs} price observations'
        elif (prices[s].dropna() <= 0).any():
            dropped[s] = 'contains non-positive prices'
        else:
            keep.append(s)
    return prices[keep].ffill(limit=FFILL_LIMIT), dropped


# ------------------------------------------------------------------ metrics -
def _max_drawdown(equity: pd.Series, initial: float) -> float:
    eq = pd.concat([pd.Series([initial]), equity.reset_index(drop=True)], ignore_index=True)
    return float((eq / eq.cummax() - 1.0).min())


def compute_metrics(returns: pd.Series, equity: pd.Series, initial: float, rf: float,
                    bench_returns: pd.Series | None = None) -> dict:
    """Performance and risk metrics for one daily simple-return series."""
    log_r = pd.DataFrame({'p': np.log1p(returns.clip(lower=-0.999999))})
    base = portfolio_metrics(np.array([1.0]), log_r, rf_daily=rf / TRADING_DAYS, rf_annual=rf)
    n = len(returns)
    total = float(equity.iloc[-1] / initial - 1.0)
    cagr = float((equity.iloc[-1] / initial) ** (TRADING_DAYS / n) - 1.0) if n else np.nan
    mdd = _max_drawdown(equity, initial)
    var_es = daily_var_es(returns.values, 0.05)
    m = {
        'Final value': float(equity.iloc[-1]),
        'Total return': total,
        'CAGR': cagr,
        'Ann. Return': base['Ann. Return'],
        'Ann. Vol': base['Ann. Vol'],
        'Sharpe': base['Sharpe'],
        'Sortino': base['Sortino'],
        'Max Drawdown': mdd,
        'Calmar': float(cagr / abs(mdd)) if mdd < 0 else 0.0,
        'CVaR 95%': base['CVaR 95%'],
        'Daily VaR 95%': var_es['VaR'],
        'Daily ES 95%': var_es['ES'],
        'Best day': float(returns.max()),
        'Worst day': float(returns.min()),
        'Win rate (days)': float((returns > 0).mean()),
        'Trading days': int(n),
    }
    if bench_returns is not None:
        b = bench_returns.reindex(returns.index).fillna(0.0)
        rf_d = rf / TRADING_DAYS
        var_b = float(b.var())
        beta = float(np.cov(returns - rf_d, b - rf_d)[0, 1] / var_b) if var_b > 0 else np.nan
        alpha = float(((returns - rf_d).mean() - beta * (b - rf_d).mean()) * TRADING_DAYS) \
            if np.isfinite(beta) else np.nan
        active = returns - b
        te = float(active.std() * np.sqrt(TRADING_DAYS))
        up, down = b > 0, b < 0
        m.update({
            'Beta': beta,
            'Alpha (ann.)': alpha,
            'Tracking error': te,
            'Information ratio': float(active.mean() * TRADING_DAYS / te) if te > 0 else np.nan,
            'Correlation to benchmark': float(returns.corr(b)),
            'Up capture': float(returns[up].mean() / b[up].mean()) if up.any() and b[up].mean() else np.nan,
            'Down capture': float(returns[down].mean() / b[down].mean()) if down.any() and b[down].mean() else np.nan,
        })
    return m


def _benchmark_series(bench_prices: pd.Series | None, index: pd.DatetimeIndex,
                      p0_date: pd.Timestamp) -> pd.Series | None:
    """Benchmark daily simple returns on the simulation days (None if unusable)."""
    if bench_prices is None or bench_prices.dropna().empty:
        return None
    full = bench_prices.sort_index().dropna()
    full = full[~full.index.duplicated(keep='last')]
    aligned = full.reindex(full.index.union(index)).ffill()
    ret = aligned.pct_change(fill_method=None).reindex(index)
    # need price history before the first simulated day to have a first return
    if full.index.min() > p0_date or ret.isna().all():
        return None
    return ret.fillna(0.0)


# ------------------------------------------------------------------- engine -
def run_backtest(prices: pd.DataFrame, cfg: SimulationConfig, meta: pd.DataFrame,
                 benchmark_prices: pd.Series | None = None, benchmark_label: str = '',
                 progress: Progress | None = None, fetched_at: str = '',
                 source: str = '') -> SimulationResult:
    """Run the walk-forward simulation described in the module docstring."""
    prices, dropped = prepare_prices(prices, cfg.symbols)
    cols = list(prices.columns)
    if len(cols) < 2:
        raise SimulationError('Fewer than two stocks have usable price history.')

    idx = prices.index
    log_ret = np.log(prices / prices.shift(1))
    simple = prices.pct_change(fill_method=None)

    in_window = np.flatnonzero((idx >= pd.Timestamp(cfg.start)) & (idx <= pd.Timestamp(cfg.end)))
    if len(in_window) < 5:
        raise SimulationError('Fewer than 5 trading days fall inside the selected range.')
    p0, pe = int(in_window[0]), int(in_window[-1])
    if p0 < cfg.lookback + 1:
        raise SimulationError(
            f'Not enough history before the start date for a {cfg.lookback}-day lookback. '
            'Choose a later start date or a shorter lookback.')

    reb = list(range(p0, pe, cfg.step))   # never rebalance on the final day (cost, no benefit)
    warnings: list[str] = []
    value = float(cfg.initial_capital)
    w_drift = pd.Series(0.0, index=cols)
    w_target = pd.Series(0.0, index=cols)
    equity_parts, weights_rows, log_rows = [], {}, []
    cap_warned = False

    for k, p in enumerate(reb):
        if progress:
            progress(k / len(reb), f'Rebalancing {k + 1}/{len(reb)} — {idx[p].date()}')
        p_next = reb[k + 1] if k + 1 < len(reb) else pe + 1

        window = log_ret.iloc[p - cfg.lookback:p]
        eligible = list(window.columns[window.notna().all()])
        if len(eligible) >= 2:
            if cfg.max_weight * len(eligible) < 1.0 - 1e-9 and not cap_warned:
                cap_warned = True
                warnings.append(
                    f'{idx[p].date()}: only {len(eligible)} stocks had a complete lookback window, '
                    f'fewer than the {int(np.ceil(1 / cfg.max_weight))} a {cfg.max_weight:.0%} cap needs; '
                    'the cap was relaxed to 1/N at such rebalances.')
            w_new = compute_weights(window[eligible], cfg).reindex(cols).fillna(0.0)
        elif k == 0:
            raise SimulationError('Fewer than two stocks have a complete lookback window at the start date.')
        else:
            w_new = w_target
            warnings.append(f'{idx[p].date()}: too few eligible stocks — previous weights kept.')
        w_target = w_new

        traded = float((w_target - w_drift).abs().sum())
        cost = value * traded * cfg.cost_bps / 1e4
        holdings = (value - cost) * w_target.values

        r = np.nan_to_num(simple.iloc[p:p_next].values, nan=0.0, posinf=0.0, neginf=0.0)
        r = np.clip(r, -0.999, None)
        path_values = holdings * np.cumprod(1.0 + r, axis=0)
        port = path_values.sum(axis=1)
        equity_parts.append(pd.Series(port, index=idx[p:p_next]))

        value = float(port[-1])
        w_drift = pd.Series(path_values[-1] / value, index=cols)
        weights_rows[idx[p]] = w_target
        log_rows.append({
            'Date': idx[p], 'Eligible stocks': len(eligible),
            'Holdings': int((w_target > 1e-4).sum()),
            'Effective N': float(1.0 / (w_target ** 2).sum()),
            'Traded (% of portfolio)': traded, 'Turnover (one-way)': traded / 2.0,
            'Cost': cost,
        })
    if progress:
        progress(1.0, 'Computing results…')

    equity = pd.concat(equity_parts)
    returns = equity / equity.shift(1, fill_value=cfg.initial_capital) - 1.0
    weights_history = pd.DataFrame(weights_rows).T
    weights_history.index.name = 'Date'
    rebalance_log = pd.DataFrame(log_rows).set_index('Date')

    bench_ret = _benchmark_series(benchmark_prices, equity.index, idx[p0])
    bench_equity = bench_metrics = None
    if bench_ret is not None:
        bench_equity = cfg.initial_capital * (1.0 + bench_ret).cumprod()
        bench_metrics = compute_metrics(bench_ret, bench_equity, cfg.initial_capital, cfg.rf)
    elif cfg.benchmark != 'NONE':
        warnings.append('Benchmark data was unavailable; comparison is omitted.')

    metrics = compute_metrics(returns, equity, cfg.initial_capital, cfg.rf, bench_ret)
    metrics.update({
        'Rebalances': len(reb),
        'Avg turnover / rebalance': float(rebalance_log['Turnover (one-way)'].iloc[1:].mean())
        if len(rebalance_log) > 1 else 0.0,
        'Total costs paid': float(rebalance_log['Cost'].sum()),
        'Avg holdings': float(rebalance_log['Holdings'].mean()),
        'Avg effective N': float(rebalance_log['Effective N'].mean()),
    })
    if metrics['Trading days'] < 30:
        warnings.append('Fewer than 30 trading days: annualised figures are extrapolations.')

    asset_stats = _asset_stats(prices, log_ret, simple, meta, p0, pe, w_target, weights_history)

    result = SimulationResult(
        config=cfg, equity=equity, returns=returns,
        benchmark_equity=bench_equity, benchmark_label=benchmark_label,
        weights_history=weights_history, final_weights=w_target[w_target > 1e-6].sort_values(ascending=False),
        rebalance_log=rebalance_log, metrics=metrics, benchmark_metrics=bench_metrics,
        asset_stats=asset_stats, dropped=dropped, warnings=warnings,
        fetched_at=fetched_at, source=source,
        prices=prices.iloc[p0 - 1:pe + 1].copy())

    if cfg.mc_enabled:
        try:
            tail = simple.iloc[-max(cfg.lookback, 126):][cols].fillna(0.0)
            proj_returns = tail @ w_target.values
            result.projection = project_portfolio(
                proj_returns, float(equity.iloc[-1]), cfg.mc_horizon, cfg.mc_paths,
                cfg.mc_method, cfg.seed)
        except SimulationError as exc:
            warnings.append(f'Projection skipped: {exc}')
    return result


def _asset_stats(prices: pd.DataFrame, log_ret: pd.DataFrame, simple: pd.DataFrame,
                 meta: pd.DataFrame, p0: int, pe: int, w_final: pd.Series,
                 weights_history: pd.DataFrame) -> pd.DataFrame:
    info = meta.drop_duplicates('yahoo').set_index('yahoo')
    seg = log_ret.iloc[p0:pe + 1]
    first_px = prices.iloc[p0 - 1]
    last_px = prices.iloc[pe]
    last_chg = simple.iloc[pe]
    out = pd.DataFrame({
        'Company': info['name'].reindex(prices.columns),
        'Sector': info['sector'].reindex(prices.columns),
        'Last price': last_px,
        'Day change': last_chg,
        'Period return': last_px / first_px - 1.0,
        'Ann. vol': seg.std() * np.sqrt(TRADING_DAYS),
        'Latest weight': w_final,
        'Avg weight': weights_history.mean(),
    })
    out.index.name = 'Symbol'
    return out.sort_values('Latest weight', ascending=False)
