"""
Rendering for the Live Simulation page: results dashboard, downloads and the live
market board. Kept separate from the page script so the page stays a readable
"configure → validate → run → results" flow.
"""
from __future__ import annotations

import html
import io
import json
import zipfile
from datetime import datetime, UTC

import numpy as np
import pandas as pd
import streamlit as st

from .safe import safe_csv
from ..data.loader import DataFetchError, fetch_latest_quotes
from ..data.markets import BY_ID, venue_status
from ..data.universe import MARKETS, market_status
from ..simulation.models import STRATEGIES, SimulationResult
from . import charts
from .components import empty_state, show_chart
from .formatting import metrics_frame, money, num, pct
from .glossary import GLOSSARY

CURRENCY_NOTE = 'Both markets selected: values are in local-currency units without FX conversion.'


# ------------------------------------------------------------------ helpers --
def drawdown(equity: pd.Series, initial: float) -> pd.Series:
    return equity / equity.cummax().clip(lower=initial) - 1.0


def build_zip(result: SimulationResult) -> bytes:
    """All result tables, the exact configuration and a README, as one ZIP."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, table in result.export_tables().items():
            z.writestr(f'{name}.csv', safe_csv(table))
        if result.projection:
            z.writestr('projection_bands.csv', safe_csv(result.projection['bands']))
            z.writestr('projection_summary.json', json.dumps(result.projection['terminal'], indent=2))
        z.writestr('configuration.json', json.dumps(result.config.to_dict(), indent=2))
        z.writestr('README.txt', (
            'Eigenfolio live simulation export\n'
            f'Generated: {datetime.now(UTC).isoformat(timespec="seconds")} UTC\n'
            f'Data: {result.source} (retrieved {result.fetched_at} UTC)\n'
            'Historical simulation on today\'s index constituents (survivorship bias); '
            'educational use only, not investment advice.\n'))
    return buf.getvalue()


def _delta(a: float | None, b: float | None, kind: str = 'pp') -> str | None:
    if a is None or b is None or any(isinstance(x, float) and np.isnan(x) for x in (a, b)):
        return None
    d = a - b
    return f'{d * 100:+.2f} pp vs benchmark' if kind == 'pp' else f'{d:+.2f} vs benchmark'


# ---------------------------------------------------------------- dashboard --
@st.fragment
def render_results(result: SimulationResult, currency: str, both_markets: bool) -> None:
    """Results dashboard. A fragment, so tab widgets rerun only this block."""
    cfg, m, b = result.config, result.metrics, result.benchmark_metrics
    bm = b or {}

    if result.warnings:
        with st.expander(f'Notes and warnings ({len(result.warnings)})', expanded=True):
            for w in result.warnings:
                st.warning(w)
    if both_markets:
        st.caption(CURRENCY_NOTE)

    r1 = st.columns(4)
    r1[0].metric('Final value', money(m['Final value'], currency), pct(m['Total return']) + ' total',
                 border=True, help='Portfolio value after transaction costs.')
    r1[1].metric('CAGR', pct(m['CAGR']), _delta(m['CAGR'], bm.get('CAGR')), border=True,
                 help='Compound annual growth rate of the simulated portfolio.')
    r1[2].metric('Sharpe ratio', num(m['Sharpe']), _delta(m['Sharpe'], bm.get('Sharpe'), 'abs'),
                 border=True, help=GLOSSARY['Sharpe Ratio'])
    r1[3].metric('Max drawdown', pct(m['Max Drawdown']),
                 _delta(m['Max Drawdown'], bm.get('Max Drawdown')), border=True,
                 help=GLOSSARY['Maximum Drawdown'])
    r2 = st.columns(4)
    r2[0].metric('Volatility (ann.)', pct(m['Ann. Vol']), border=True, help=GLOSSARY['Volatility'])
    r2[1].metric('Beta' if 'Beta' in m else 'Sortino',
                 num(m.get('Beta', m['Sortino'])), border=True,
                 help=GLOSSARY['Beta'] if 'Beta' in m else GLOSSARY['Sortino Ratio'])
    r2[2].metric('Avg turnover / rebalance', pct(m['Avg turnover / rebalance'], 1), border=True,
                 help=GLOSSARY['Turnover'])
    r2[3].metric('Costs paid', money(m['Total costs paid'], currency), border=True,
                 help=f'{cfg.cost_bps:g} bps on traded notional, including the initial purchase.')

    tabs = st.tabs(['Performance', 'Allocation', 'Risk & metrics', 'Trading',
                    'Projection', 'Stocks', 'Data & method'])

    with tabs[0]:
        show_chart(charts.equity_chart(result.equity, result.benchmark_equity,
                                       result.benchmark_label, currency), key='sim_equity')
        dd = drawdown(result.equity, cfg.initial_capital)
        bdd = drawdown(result.benchmark_equity, cfg.initial_capital) \
            if result.benchmark_equity is not None else None
        c1, c2 = st.columns(2)
        with c1:
            show_chart(charts.drawdown_compare_chart(dd, bdd, result.benchmark_label), key='sim_dd')
        with c2:
            show_chart(charts.returns_histogram(result.returns), key='sim_hist')
        heat = charts.monthly_returns_heatmap(result.returns)
        if heat is not None:
            show_chart(heat, key='sim_heat')
        with st.expander('View chart data (accessible table)'):
            table = pd.DataFrame({'Strategy value': result.equity, 'Drawdown': dd})
            if result.benchmark_equity is not None:
                table['Benchmark value'] = result.benchmark_equity
            st.dataframe(table.style.format({'Strategy value': '{:,.0f}', 'Benchmark value': '{:,.0f}',
                                             'Drawdown': '{:.2%}'}), width='stretch')

    with tabs[1]:
        fw = result.final_weights
        stats = result.asset_stats
        c1, c2 = st.columns([1.2, 1])
        with c1:
            show_chart(charts.allocation_bar(fw, stats['Company']), key='sim_alloc')
        with c2:
            sector = stats['Sector'].reindex(fw.index)
            show_chart(charts.sector_donut(fw.groupby(sector).sum()), key='sim_sector')
        k = st.columns(3)
        k[0].metric('Holdings', f'{len(fw)}', border=True)
        k[1].metric('Effective N (1/HHI)', num(1.0 / float((fw ** 2).sum()), 1), border=True,
                    help=GLOSSARY['HHI / Effective N'])
        k[2].metric('Largest position', f'{fw.index[0]} · {pct(fw.iloc[0], 1)}', border=True)
        wt = charts.weights_over_time_chart(result.weights_history)
        if wt is not None:
            show_chart(wt, key='sim_wot')
        held = stats[stats['Latest weight'] > 1e-6].reset_index()
        st.dataframe(
            held[['Symbol', 'Company', 'Sector', 'Latest weight', 'Avg weight', 'Period return',
                  'Ann. vol', 'Last price', 'Day change']],
            hide_index=True, width='stretch',
            column_config={
                'Latest weight': st.column_config.ProgressColumn('Latest weight', format='percent',
                                                                 min_value=0, max_value=float(max(cfg.max_weight, held['Latest weight'].max()))),
                'Avg weight': st.column_config.NumberColumn('Avg weight', format='percent'),
                'Period return': st.column_config.NumberColumn('Period return', format='percent'),
                'Ann. vol': st.column_config.NumberColumn('Ann. vol', format='percent'),
                'Last price': st.column_config.NumberColumn('Last price', format='%.2f'),
                'Day change': st.column_config.NumberColumn('Day change', format='percent'),
            })

    with tabs[2]:
        cols = {'Strategy': m}
        if b:
            cols['Benchmark'] = {k: v for k, v in b.items() if k in m}
        shown = [k for k in m if k not in ('Rebalances', 'Avg turnover / rebalance',
                                           'Total costs paid', 'Avg holdings', 'Avg effective N')]
        frame = metrics_frame({n: {k: v[k] for k in shown if k in v} for n, v in cols.items()}, currency)
        st.dataframe(frame, width='stretch')
        rv = charts.rolling_vol_chart(result.returns)
        if rv is not None:
            show_chart(rv, key='sim_rollvol')
        with st.expander('What do these metrics mean?'):
            for term in ('Sharpe Ratio', 'Sortino Ratio', 'Maximum Drawdown', 'VaR (Value at Risk)',
                         'CVaR / Expected Shortfall', 'Beta', 'Alpha', 'Tracking Error', 'Calmar Ratio'):
                st.markdown(f'- **{term}** — {GLOSSARY[term]}')

    with tabs[3]:
        log = result.rebalance_log
        t = st.columns(3)
        t[0].metric('Rebalances', f'{len(log)}', border=True)
        t[1].metric('Avg one-way turnover', pct(m['Avg turnover / rebalance'], 1), border=True)
        t[2].metric('Total costs', money(m['Total costs paid'], currency), border=True)
        show_chart(charts.turnover_chart(log), key='sim_turn')
        st.dataframe(log.style.format({'Effective N': '{:.1f}', 'Traded (% of portfolio)': '{:.2%}',
                                       'Turnover (one-way)': '{:.2%}', 'Cost': '{:,.0f}'}),
                     width='stretch')

    with tabs[4]:
        proj = result.projection
        if not cfg.mc_enabled:
            empty_state('Projection is switched off', 'Enable it under “Projection” in the configuration '
                        'and run the simulation again.')
        elif proj is None:
            empty_state('Projection unavailable', 'There was not enough data to build a projection.')
        else:
            s = proj['terminal']
            st.caption(f"{s['paths']:,} simulated paths · {s['horizon_days']} trading days ahead · "
                       f"{s['method']}. A range of scenarios if the recent past were representative — "
                       'not a forecast.')
            p = st.columns(4)
            p[0].metric('Median ending value', money(s['median_value'], currency), border=True)
            p[1].metric('5th – 95th percentile',
                        f"{money(s['p5_value'], currency)} – {money(s['p95_value'], currency)}", border=True)
            p[2].metric('Probability of a loss', pct(s['prob_loss'], 1), border=True)
            p[3].metric('Horizon VaR / ES (95%)', f"{pct(s['var95_return'], 1)} / {pct(s['es95_return'], 1)}",
                        border=True, help='Return at the 5th percentile, and the average of outcomes at or below it.')
            show_chart(charts.projection_fan_chart(proj['bands'], s['start_value'], currency), key='sim_fan')
            c1, c2 = st.columns(2)
            with c1:
                show_chart(charts.terminal_histogram(proj['terminal_values'], s['start_value']), key='sim_term')
            with c2:
                st.markdown('**Scenario statistics**')
                st.dataframe(pd.DataFrame({
                    'Mean ending value': [money(s['mean_value'], currency)],
                    'P(gain > 10%)': [pct(s['prob_gain_10pct'], 1)],
                    'Median max drawdown': [pct(s['median_max_drawdown'], 1)],
                    '5th-pct max drawdown': [pct(s['p5_max_drawdown'], 1)],
                }).T.rename(columns={0: 'Value'}), width='stretch')

    with tabs[5]:
        stats = result.asset_stats.reset_index()
        f1, f2, f3 = st.columns([2, 1, 1], vertical_alignment='bottom')
        sectors = f1.multiselect('Sector', sorted(stats['Sector'].dropna().unique()), key='res_sector')
        held_only = f2.toggle('Held positions only', key='res_held')
        sort_by = f3.selectbox('Sort by', ['Latest weight', 'Period return', 'Ann. vol', 'Symbol'],
                               key='res_sort')
        view = stats
        if sectors:
            view = view[view['Sector'].isin(sectors)]
        if held_only:
            view = view[view['Latest weight'] > 1e-6]
        view = view.sort_values(sort_by, ascending=(sort_by == 'Symbol'))
        if view.empty:
            empty_state('No stocks match', 'Clear a filter to see stocks again.')
        else:
            st.dataframe(view, hide_index=True, width='stretch', column_config={
                'Latest weight': st.column_config.NumberColumn(format='percent'),
                'Avg weight': st.column_config.NumberColumn(format='percent'),
                'Period return': st.column_config.NumberColumn(format='percent'),
                'Ann. vol': st.column_config.NumberColumn(format='percent'),
                'Day change': st.column_config.NumberColumn(format='percent'),
                'Last price': st.column_config.NumberColumn(format='%.2f')})
            default = [s for s in result.final_weights.index[:3] if s in set(view['Symbol'])]
            pick = st.multiselect('Compare price paths', list(view['Symbol']), default=default,
                                  max_selections=8, key='res_pick')
            if pick and result.prices is not None:
                show_chart(charts.indexed_stock_chart(result.prices[pick]), key='sim_stocks')

    with tabs[6]:
        st.markdown(f'''
**Method.** {STRATEGIES[cfg.strategy]['label']} — {STRATEGIES[cfg.strategy]['help']}
Rebalanced **{cfg.rebalance.lower()}** using the trailing **{cfg.lookback}** trading days of
returns that end the day before the weights take effect (no look-ahead).
Max weight **{cfg.max_weight:.0%}** per stock, long-only, fully invested, costs **{cfg.cost_bps:g} bps** on
traded notional, risk-free rate **{cfg.rf:.2%}**.

**Read with care.**
- The universe is *today's* constituent list applied to the past → **survivorship bias**; results are optimistic.
- No taxes, market impact, liquidity limits or FX conversion.
- Prices are Yahoo Finance adjusted closes (delayed / end-of-day).
''')
        st.caption(f'Data retrieved {result.fetched_at} UTC · {result.source}')
        if result.dropped:
            st.markdown(f'**Excluded symbols ({len(result.dropped)})**')
            st.dataframe(pd.DataFrame({'Symbol': list(result.dropped), 'Reason': list(result.dropped.values())}),
                         hide_index=True, width='stretch')
        with st.expander('Exact configuration (reproducible)'):
            st.json(cfg.to_dict(), expanded=False)

    st.download_button('Download all results (ZIP)', build_zip(result), icon=':material/download:',
                       file_name=f'eigenfolio_simulation_{cfg.start}_{cfg.end}.zip',
                       mime='application/zip', type='primary', key='dl_zip')


# --------------------------------------------------------------- live board --
def _board_table(quotes: pd.DataFrame, universe: pd.DataFrame) -> pd.DataFrame:
    info = universe.drop_duplicates('yahoo').set_index('yahoo')
    q = quotes.copy()
    q['Symbol'] = q['Ticker'].map(info['symbol'])
    q['Company'] = q['Ticker'].map(info['name'])
    q['Sector'] = q['Ticker'].map(info['sector'])
    q['Market'] = q['Ticker'].map(info['market'])
    q['Change'] = q['Change %'] / 100.0
    return q[['Symbol', 'Company', 'Sector', 'Market', 'Last Price', 'Change']].rename(
        columns={'Last Price': 'Last price'})


def render_live_board(universe: pd.DataFrame, markets: list[str], auto: bool, every: int) -> None:
    """Latest quotes for the selected universe; refreshes itself when ``auto``."""

    def board() -> None:
        chips = []
        for k in markets:
            s = market_status(k)
            cls = 'open' if s['open'] else 'closed'
            chips.append(f'<span class="ef-chip {cls}"><span class="ef-dot"></span>'
                         f'{html.escape(MARKETS[k].exchange)}: {html.escape(str(s["label"]))} · '
                         f'{html.escape(str(s["local_time"]))}</span>')
        st.markdown(' '.join(chips) + ' <span class="ef-muted">· approximate; holidays not modelled</span>',
                    unsafe_allow_html=True)
        refresh = st.button('Refresh quotes', icon=':material/refresh:', key='board_refresh')
        try:
            data = fetch_latest_quotes(list(universe['yahoo']), force_refresh=refresh,
                                       ttl=max(every - 5, 30) if auto else 120)
        except DataFetchError as exc:
            st.error(f'Quotes are unavailable right now: {exc}')
            return
        table = _board_table(data['quotes'], universe)
        valid = table.dropna(subset=['Change'])
        adv = int((valid['Change'] > 0).sum())
        k = st.columns(4)
        k[0].metric('Quotes loaded', f'{len(table)} / {len(universe)}', border=True)
        k[1].metric('Advancers / decliners', f'{adv} / {len(valid) - adv}', border=True)
        k[2].metric('Average change', pct(valid['Change'].mean()) if len(valid) else '—', border=True)
        k[3].metric('Last updated', datetime.now(UTC).strftime('%H:%M:%S UTC'), border=True,
                    help='Quote time depends on Yahoo Finance; free data is delayed.')
        if len(valid) >= 4:
            g, l = st.columns(2)
            fmt = {'Change': '{:+.2%}', 'Last price': '{:,.2f}'}
            g.markdown('**Top gainers**')
            g.dataframe(valid.nlargest(5, 'Change')[['Symbol', 'Last price', 'Change']].style.format(fmt),
                        hide_index=True, width='stretch')
            l.markdown('**Top decliners**')
            l.dataframe(valid.nsmallest(5, 'Change')[['Symbol', 'Last price', 'Change']].style.format(fmt),
                        hide_index=True, width='stretch')
        st.dataframe(table.sort_values('Change', ascending=False), hide_index=True, width='stretch',
                     column_config={'Change': st.column_config.NumberColumn('Change', format='percent'),
                                    'Last price': st.column_config.NumberColumn('Last price', format='%.2f')})
        if data.get('failed_tickers'):
            st.caption('No quote for: ' + ', '.join(data['failed_tickers'][:20]))
        st.caption('Delayed data from Yahoo Finance; not tick-by-tick real-time.')

    st.fragment(run_every=(every if auto else None))(board)()


# ------------------------------------------------------- multi-venue board --
def render_venue_board(universe: pd.DataFrame, auto: bool, every: int, quote_fn=None) -> None:
    """Latest quotes for a multi-venue universe (local currency, one row per instrument)."""
    quote_fn = quote_fn or fetch_latest_quotes

    def board() -> None:
        chips = []
        for vid in universe['venue'].dropna().unique():
            v = BY_ID.get(vid)
            if v is None:
                continue
            s = venue_status(v)
            cls = 'open' if s['open'] else 'closed'
            chips.append(f'<span class="ef-chip {cls}"><span class="ef-dot"></span>'
                         f'{html.escape(v.short)}: {html.escape(str(s["label"]))} · '
                         f'{html.escape(str(s["local_time"]))}</span>')
        if chips:
            st.markdown(' '.join(chips) + ' <span class="ef-muted">· approximate; holidays not modelled</span>',
                        unsafe_allow_html=True)
        refresh = st.button('Refresh quotes', icon=':material/refresh:', key='board_refresh')
        shown = universe.drop_duplicates('yahoo').head(150)
        if len(universe.drop_duplicates('yahoo')) > len(shown):
            st.caption(f'Showing the 150 largest of {len(universe)} selected instruments.')
        try:
            data = quote_fn(list(shown['yahoo']), force_refresh=refresh, ttl=max(every - 5, 30) if auto else 120)
        except DataFetchError as exc:
            st.error(f'Quotes are unavailable right now: {exc}')
            return
        info = shown.set_index('yahoo')
        q = data['quotes'].copy()
        q['Symbol'] = q['Ticker'].map(info['symbol'])
        q['Company'] = q['Ticker'].map(info['name'])
        q['Market'] = q['Ticker'].map(info['market'])
        q['Currency'] = q['Ticker'].map(info['currency'])
        q['Change'] = q['Change %'] / 100.0
        q = q.rename(columns={'Last Price': 'Last price'})[
            ['Symbol', 'Company', 'Market', 'Currency', 'Last price', 'Change']]
        valid = q.dropna(subset=['Change'])
        adv = int((valid['Change'] > 0).sum())
        k = st.columns(4)
        k[0].metric('Quotes loaded', f'{len(q)} / {len(shown)}', border=True)
        k[1].metric('Advancers / decliners', f'{adv} / {len(valid) - adv}', border=True)
        k[2].metric('Average change', pct(valid['Change'].mean()) if len(valid) else '—', border=True)
        k[3].metric('Last updated', datetime.now(UTC).strftime('%H:%M:%S UTC'), border=True,
                    help='Quote time depends on Yahoo Finance; free data is delayed.')
        st.dataframe(q.sort_values('Change', ascending=False), hide_index=True, width='stretch',
                     column_config={'Change': st.column_config.NumberColumn('Change', format='percent'),
                                    'Last price': st.column_config.NumberColumn('Last price (local)', format='%.2f')})
        if data.get('failed_tickers'):
            st.caption('No quote for: ' + ', '.join(data['failed_tickers'][:20]))
        st.caption('Prices are in each instrument’s own currency (see Currency). Delayed data; not real-time. '
                   f'Source: {data.get("source", "Yahoo Finance")}.')

    st.fragment(run_every=(every if auto else None))(board)()
