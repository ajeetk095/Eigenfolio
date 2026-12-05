"""
Plotly chart builders shared by every page.

All charts use the ``eigenfolio`` template (colour-blind-safe palette, shared
fonts, transparent background) registered in :mod:`src.ui.theme`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .theme import (BENCHMARK_COLOR, CHART_COLORWAY, COLORS, STRATEGY_COLOR,
                    register_plotly_template)

APP_TEMPLATE = register_plotly_template()

METHOD_COLORS = {
    'Baseline (MVO)': '#0072b2',
    'Denoise (LW)': '#e69f00',
    'Cluster (K-Med)': '#009e73',
    'Combo (Den+Clust)': '#cc79a7',
}

# Re-exported so pages only need one import for plotly express figures.
px = px


def _fmt_layout(fig: go.Figure, title: str, x: str, y: str) -> go.Figure:
    fig.update_layout(title=title, xaxis_title=x, yaxis_title=y,
                      template=APP_TEMPLATE, hovermode='closest')
    return fig


# ------------------------------------------------------- research-asset charts
def price_chart(prices: pd.DataFrame, tickers: list[str]) -> go.Figure:
    fig = go.Figure()
    for t in tickers:
        fig.add_trace(go.Scatter(x=prices.index, y=prices[t], name=t,
                                 mode='lines', line=dict(width=1.6)))
    return _fmt_layout(fig, 'Historical Adjusted Close Prices', 'Date', 'Price')


def normalized_price_chart(prices: pd.DataFrame, tickers: list[str]) -> go.Figure:
    norm = prices[tickers] / prices[tickers].iloc[0] * 100
    fig = go.Figure()
    for t in tickers:
        fig.add_trace(go.Scatter(x=norm.index, y=norm[t], name=t, mode='lines',
                                 line=dict(width=1.4)))
    return _fmt_layout(fig, 'Normalized Performance (start = 100)', 'Date', 'Index')


def allocation_pie(weights: dict[str, float], title: str) -> go.Figure:
    items = {t: w for t, w in weights.items() if w > 0.005}
    fig = go.Figure(go.Pie(labels=list(items), values=list(items.values()),
                           hole=0.42, textinfo='label+percent',
                           textposition='outside', automargin=True,
                           marker=dict(colors=CHART_COLORWAY * 4)))
    fig.update_layout(title=title, template=APP_TEMPLATE, showlegend=False)
    return fig


def weights_bar_chart(weights_by_method: dict[str, list[float]],
                      tickers: list[str]) -> go.Figure:
    fig = go.Figure()
    for name, w in weights_by_method.items():
        fig.add_trace(go.Bar(x=tickers, y=np.asarray(w) * 100, name=name,
                             marker_color=METHOD_COLORS.get(name, '#888')))
    fig.update_layout(barmode='group')
    fig.add_hline(y=15, line_dash='dash', line_color=COLORS['negative'],
                  annotation_text='15% cap')
    return _fmt_layout(fig, 'Portfolio Weights vs. the 15% Cap', 'Asset', 'Weight (%)')


def risk_return_scatter(mu: pd.Series, S: pd.DataFrame,
                        weights_by_method: dict[str, list[float]]) -> go.Figure:
    fig = go.Figure()
    vols = np.sqrt(np.diag(S.values))
    fig.add_trace(go.Scatter(x=vols, y=mu.values, mode='markers+text',
                             text=list(mu.index), textposition='top center',
                             name='Assets', marker=dict(size=9, color='#555')))
    for name, w in weights_by_method.items():
        w = np.asarray(w)
        pv = float(np.sqrt(w @ S.values @ w))
        pr = float(w @ mu.values)
        fig.add_trace(go.Scatter(x=[pv], y=[pr], mode='markers', name=name,
                                 marker=dict(size=14, symbol='star',
                                             color=METHOD_COLORS.get(name, '#888'))))
    return _fmt_layout(fig, 'Risk-Return Map (training-period estimates)',
                       'Annualised Volatility', 'Annualised Expected Return')


def frontier_chart(frontier: pd.DataFrame,
                   weights_by_method: dict[str, list[float]],
                   mu: pd.Series, S: pd.DataFrame) -> go.Figure:
    fig = risk_return_scatter(mu, S, weights_by_method)
    if frontier is not None and len(frontier):
        fig.add_trace(go.Scatter(x=frontier['vol'], y=frontier['ret'],
                                 mode='lines', name='Efficient Frontier',
                                 line=dict(color=COLORS['brand'], width=2.5)))
    return fig


def cumulative_return_chart(cum_by_method: dict[str, pd.Series], title: str) -> go.Figure:
    fig = go.Figure()
    for name, cum in cum_by_method.items():
        fig.add_trace(go.Scatter(x=cum.index, y=(cum - 1) * 100, name=name, mode='lines',
                                 line=dict(color=METHOD_COLORS.get(name, '#888'), width=2)))
    fig.add_hline(y=0, line_dash='dot', line_color='black')
    return _fmt_layout(fig, title, 'Date', 'Cumulative Return (%)')


def drawdown_chart(dd_by_method: dict[str, pd.Series]) -> go.Figure:
    fig = go.Figure()
    for name, dd in dd_by_method.items():
        fig.add_trace(go.Scatter(x=dd.index, y=dd * 100, name=name, mode='lines',
                                 line=dict(color=METHOD_COLORS.get(name, '#888'), width=1.5),
                                 fill='tozeroy', fillcolor='rgba(150,150,150,0.10)'))
    return _fmt_layout(fig, 'Drawdown Comparison', 'Date', 'Drawdown (%)')


def correlation_heatmap(corr: pd.DataFrame, title: str) -> go.Figure:
    fig = go.Figure(go.Heatmap(z=corr.values, x=list(corr.columns), y=list(corr.index),
                               zmin=-1, zmax=1, colorscale='RdYlGn',
                               colorbar=dict(title='ρ'),
                               hovertemplate='%{y} vs %{x}: %{z:.2f}<extra></extra>'))
    fig.update_layout(title=title, template=APP_TEMPLATE)
    return fig


def eigenvalue_chart(eig_sample: np.ndarray, eig_lw: np.ndarray) -> go.Figure:
    idx = np.arange(len(eig_sample))
    fig = go.Figure()
    fig.add_trace(go.Bar(x=idx - 0.2, y=eig_sample, width=0.38, name='Sample covariance',
                         marker_color='#0072b2'))
    fig.add_trace(go.Bar(x=idx + 0.2, y=eig_lw, width=0.38, name='Ledoit-Wolf shrunk',
                         marker_color='#e69f00'))
    return _fmt_layout(fig, 'Eigenvalue Spectrum — Shrinkage Compresses Extremes',
                       'Eigenvalue index (sorted descending)', 'Eigenvalue (annualised)')


def cluster_heatmap(corr: pd.DataFrame, labels: np.ndarray, tickers: list[str]) -> go.Figure:
    order = np.argsort(labels)
    ordered = corr.iloc[order, order]
    names = [tickers[i] for i in order]
    fig = correlation_heatmap(ordered, 'Correlation Matrix — Reordered by Cluster')
    fig.update_layout(xaxis=dict(tickvals=list(range(len(names))), ticktext=names),
                      yaxis=dict(tickvals=list(range(len(names))), ticktext=names))
    return fig


def metrics_bar_chart(table: pd.DataFrame, metric: str, period: str) -> go.Figure:
    methods = list(table.index)
    colors = [METHOD_COLORS.get(m, '#888') for m in methods]
    fig = go.Figure(go.Bar(x=methods, y=table[metric], marker_color=colors))
    return _fmt_layout(fig, f'{metric} — {period}', 'Method', metric)


def rolling_sharpe_chart(bt_windows: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(range(len(bt_windows))), y=bt_windows['Sharpe'],
                             mode='lines+markers', name='OOS Sharpe per window',
                             line=dict(color=COLORS['brand'])))
    mean_s = bt_windows['Sharpe'].mean()
    fig.add_hline(y=mean_s, line_dash='dash', line_color=COLORS['negative'],
                  annotation_text=f'Mean = {mean_s:.3f}')
    return _fmt_layout(fig, 'Walk-Forward Backtest — OOS Sharpe per Window',
                       'Window index', 'Sharpe ratio')


def backtest_wealth_chart(cum_oos: pd.Series) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=cum_oos.index, y=cum_oos.values, mode='lines',
                             name='Wealth index', line=dict(color='#009e73', width=2.2)))
    fig.add_hline(y=1.0, line_dash='dot', line_color='black')
    return _fmt_layout(fig, 'Cumulative OOS Wealth — Rolling Denoised Backtest',
                       'Date', 'Wealth (starts at 1)')


def risk_contribution_chart(rc: pd.Series, weights: pd.Series) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=list(rc.index), y=rc.values * 100, name='Risk contribution (%)',
                         marker_color=COLORS['negative']))
    fig.add_trace(go.Bar(x=list(weights.index), y=weights.values * 100, name='Weight (%)',
                         marker_color='#0072b2'))
    fig.update_layout(barmode='group')
    return _fmt_layout(fig, 'Weight vs. Risk Contribution (Baseline)', 'Asset', 'Percent')


def cluster_allocation_chart(cluster_alloc: dict) -> go.Figure:
    fig = go.Figure(go.Pie(labels=list(cluster_alloc), values=list(cluster_alloc.values()),
                           hole=0.42, textinfo='label+percent',
                           marker=dict(colors=CHART_COLORWAY)))
    fig.update_layout(title='Combination Portfolio — Cluster-Level Allocation',
                      template=APP_TEMPLATE, showlegend=False)
    return fig


# --------------------------------------------------------- simulation charts --
def equity_chart(equity: pd.Series, benchmark: pd.Series | None, benchmark_label: str,
                 currency: str = '') -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=equity.index, y=equity.values, name='Strategy', mode='lines',
                             line=dict(color=STRATEGY_COLOR, width=2.6),
                             hovertemplate='%{x|%d %b %Y}<br>Strategy: %{y:,.0f}<extra></extra>'))
    if benchmark is not None:
        fig.add_trace(go.Scatter(x=benchmark.index, y=benchmark.values,
                                 name=benchmark_label or 'Benchmark', mode='lines',
                                 line=dict(color=BENCHMARK_COLOR, width=2, dash='dash'),
                                 hovertemplate='%{x|%d %b %Y}<br>Benchmark: %{y:,.0f}<extra></extra>'))
    return _fmt_layout(fig, 'Portfolio value over time (net of costs)', 'Date',
                       f'Value ({currency})' if currency else 'Value')


def drawdown_compare_chart(strategy: pd.Series, benchmark: pd.Series | None,
                           benchmark_label: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=strategy.index, y=strategy * 100, name='Strategy', mode='lines',
                             line=dict(color=STRATEGY_COLOR, width=1.8),
                             fill='tozeroy', fillcolor='rgba(27,73,101,0.12)'))
    if benchmark is not None:
        fig.add_trace(go.Scatter(x=benchmark.index, y=benchmark * 100,
                                 name=benchmark_label or 'Benchmark', mode='lines',
                                 line=dict(color=BENCHMARK_COLOR, width=1.5, dash='dash')))
    return _fmt_layout(fig, 'Drawdown from previous peak', 'Date', 'Drawdown (%)')


def allocation_bar(weights: pd.Series, labels: pd.Series | None = None,
                   top: int = 20) -> go.Figure:
    w = weights.sort_values(ascending=False).head(top)[::-1]
    names = [(labels.get(s, s) if labels is not None else s) for s in w.index]
    fig = go.Figure(go.Bar(x=w.values * 100, y=[f'{s}' for s in w.index], orientation='h',
                           marker_color=STRATEGY_COLOR, customdata=names,
                           hovertemplate='%{customdata}<br>%{y}: %{x:.2f}%<extra></extra>'))
    fig.update_layout(height=max(320, 22 * len(w) + 120))
    return _fmt_layout(fig, f'Latest target weights — top {len(w)}', 'Weight (%)', '')


def sector_donut(sector_weights: pd.Series) -> go.Figure:
    sw = sector_weights[sector_weights > 0.001].sort_values(ascending=False)
    fig = go.Figure(go.Pie(labels=list(sw.index), values=list(sw.values), hole=0.5,
                           textinfo='percent', sort=False,
                           marker=dict(colors=CHART_COLORWAY * 2)))
    fig.update_layout(title='Sector exposure', template=APP_TEMPLATE,
                      legend=dict(orientation='v', y=0.5, yanchor='middle', x=1.02))
    return fig


def returns_histogram(returns: pd.Series) -> go.Figure:
    fig = go.Figure(go.Histogram(x=returns * 100, nbinsx=50, marker_color=STRATEGY_COLOR,
                                 opacity=0.85))
    var = np.percentile(returns, 5) * 100
    fig.add_vline(x=var, line_dash='dash', line_color=COLORS['negative'],
                  annotation_text=f'VaR 95% {var:.2f}%')
    return _fmt_layout(fig, 'Distribution of daily returns', 'Daily return (%)', 'Days')


def monthly_returns_heatmap(returns: pd.Series) -> go.Figure | None:
    """Calendar heat-map of monthly compounded returns (None if < 2 months)."""
    monthly = (1 + returns).groupby([returns.index.year, returns.index.month]).prod() - 1
    if len(monthly) < 2:
        return None
    table = monthly.unstack().reindex(columns=range(1, 13))
    names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    z = table.values * 100
    lim = float(np.nanmax(np.abs(z))) or 1.0
    fig = go.Figure(go.Heatmap(z=z, x=names, y=[str(y) for y in table.index],
                               zmin=-lim, zmax=lim, colorscale='RdYlGn',
                               colorbar=dict(title='%'), xgap=2, ygap=2,
                               hovertemplate='%{y} %{x}: %{z:.2f}%<extra></extra>'))
    fig.update_layout(title='Monthly returns (%)', template=APP_TEMPLATE,
                      yaxis=dict(autorange='reversed'))
    return fig


def weights_over_time_chart(weights_history: pd.DataFrame, top: int = 10) -> go.Figure | None:
    if len(weights_history) < 2:
        return None
    ranked = weights_history.mean().sort_values(ascending=False).head(top).index
    other = weights_history.drop(columns=ranked).sum(axis=1)
    fig = go.Figure()
    for sym in ranked:
        fig.add_trace(go.Scatter(x=weights_history.index, y=weights_history[sym] * 100,
                                 name=sym, mode='lines', stackgroup='w', line=dict(width=0.5)))
    fig.add_trace(go.Scatter(x=weights_history.index, y=other * 100, name='Others',
                             mode='lines', stackgroup='w', line=dict(width=0.5, color='#c3cfdb')))
    return _fmt_layout(fig, 'Target weights at each rebalance', 'Rebalance date', 'Weight (%)')


def turnover_chart(rebalance_log: pd.DataFrame) -> go.Figure:
    fig = go.Figure(go.Bar(x=rebalance_log.index, y=rebalance_log['Turnover (one-way)'] * 100,
                           marker_color=CHART_COLORWAY[1]))
    return _fmt_layout(fig, 'Turnover at each rebalance (one-way)', 'Rebalance date', 'Turnover (%)')


def projection_fan_chart(bands: pd.DataFrame, start_value: float,
                         currency: str = '') -> go.Figure:
    fig = go.Figure()
    x = bands.index
    fig.add_trace(go.Scatter(x=x, y=bands['P95'], mode='lines', line=dict(width=0),
                             showlegend=False, hoverinfo='skip'))
    fig.add_trace(go.Scatter(x=x, y=bands['P5'], mode='lines', line=dict(width=0),
                             fill='tonexty', fillcolor='rgba(27,73,101,0.12)',
                             name='5th–95th percentile'))
    fig.add_trace(go.Scatter(x=x, y=bands['P75'], mode='lines', line=dict(width=0),
                             showlegend=False, hoverinfo='skip'))
    fig.add_trace(go.Scatter(x=x, y=bands['P25'], mode='lines', line=dict(width=0),
                             fill='tonexty', fillcolor='rgba(27,73,101,0.25)',
                             name='25th–75th percentile'))
    fig.add_trace(go.Scatter(x=x, y=bands['P50'], mode='lines', name='Median',
                             line=dict(color=STRATEGY_COLOR, width=2.4)))
    fig.add_hline(y=start_value, line_dash='dot', line_color=BENCHMARK_COLOR,
                  annotation_text='Start value')
    return _fmt_layout(fig, 'Monte Carlo projection — range of scenarios', 'Date',
                       f'Value ({currency})' if currency else 'Value')


def terminal_histogram(values: np.ndarray, start_value: float) -> go.Figure:
    fig = go.Figure(go.Histogram(x=values, nbinsx=50, marker_color=STRATEGY_COLOR, opacity=0.85))
    fig.add_vline(x=start_value, line_dash='dash', line_color=COLORS['negative'],
                  annotation_text='Start value')
    return _fmt_layout(fig, 'Distribution of ending values', 'Ending value', 'Paths')


def indexed_stock_chart(prices: pd.DataFrame) -> go.Figure:
    norm = prices / prices.bfill().iloc[0] * 100
    fig = go.Figure()
    for c in norm.columns:
        fig.add_trace(go.Scatter(x=norm.index, y=norm[c], name=c, mode='lines',
                                 line=dict(width=1.8)))
    return _fmt_layout(fig, 'Indexed price (start = 100)', 'Date', 'Index')


def rolling_vol_chart(returns: pd.Series, window: int = 60) -> go.Figure | None:
    if len(returns) < window + 5:
        return None
    vol = returns.rolling(window).std() * np.sqrt(252) * 100
    fig = go.Figure(go.Scatter(x=vol.index, y=vol.values, mode='lines',
                               line=dict(color=STRATEGY_COLOR, width=2)))
    return _fmt_layout(fig, f'Rolling {window}-day annualised volatility', 'Date', 'Volatility (%)')
