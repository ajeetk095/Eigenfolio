"""Live Simulation — run portfolio simulations on NASDAQ / NSE top-100 market data.

Flow:  Page header → Configuration (filters) → Validation + Run → Results.
A second tab shows a live quote board for the same universe.
"""
from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from src.data.loader import DataFetchError, fetch_price_history_partial
from src.data.universe import (BENCHMARKS, BOTH, COUNTRY_OPTIONS, MARKETS, benchmark_for,
                               country_label, default_rf, load_universes,
                               select_top_n)
from src.simulation.models import (LOOKBACK_OPTIONS, MC_METHODS, REBALANCE_STEPS, STRATEGIES,
                                   SimulationConfig, SimulationError)
from src.simulation.ranges import DEFAULT_PRESET, PRESETS, resolve_range
from src.simulation.service import run_simulation
from src.simulation.validation import has_errors, validate_config
from src.ui import charts
from src.ui.components import empty_state, filter_panel, page_header, section, show_chart
from src.ui.prefs import get_pref
from src.ui.simulation_view import render_live_board, render_results
from src.ui.state import log_activity, notify

page_header('live_simulation')

today = date.today()

# =========================================================== stock spotlight ==
focus = st.session_state.get('focus_symbol')
if focus:
    with st.container(border=True):
        c1, c2 = st.columns([5, 1], vertical_alignment='center')
        all_u = load_universes(BOTH)
        row = all_u[all_u['yahoo'] == focus]
        name = f"{row.iloc[0]['symbol']} — {row.iloc[0]['name']}" if len(row) else focus
        c1.markdown(f'**Stock spotlight: {name}** (opened from search)')
        if c2.button('Close', key='close_focus', icon=':material/close:'):
            st.session_state.pop('focus_symbol', None)
            st.rerun()
        try:
            got = fetch_price_history_partial([focus], (today - timedelta(days=365)).isoformat(),
                                              today.isoformat())
            px_series = got['prices'][focus].dropna()
            show_chart(charts.indexed_stock_chart(px_series.to_frame(focus)), key='spot_chart')
            ret = px_series.iloc[-1] / px_series.iloc[0] - 1
            st.caption(f'Last close {px_series.iloc[-1]:,.2f} · 1-year change {ret:+.1%} · '
                       f'{got["source"]}')
        except DataFetchError as exc:
            st.warning(f'Price history for {name} is unavailable: {exc}')

tab_sim, tab_live = st.tabs(['Simulation', 'Live market board'])

with tab_sim:
    # ====================================================== 1. configuration ==
    section('1 · Configure', 'Choose the market, period, universe and strategy. Nothing runs until you press '
                             '“Run simulation”.')
    with filter_panel('Market & period'):
        a, b = st.columns([1.2, 1])
        country = a.radio('Country / market', COUNTRY_OPTIONS, format_func=country_label,
                          index=COUNTRY_OPTIONS.index(get_pref('country')), key='sim_country',
                          help='NASDAQ top 100 (United States), NSE top 100 / NIFTY 100 (India), or both.')
        presets = list(PRESETS)
        default_range = get_pref('range') if get_pref('range') in presets else DEFAULT_PRESET
        preset = b.selectbox('Time range', presets, index=presets.index(default_range), key='sim_range',
                             help='The simulated window. Earlier prices are also downloaded for the '
                                  'strategy lookback, so a longer lookback needs more history.')
        custom = None
        if preset == 'Custom':
            custom = b.date_input('Custom dates', value=(today - timedelta(days=365), today),
                                  max_value=today, key='sim_custom_dates')
        try:
            start, end = resolve_range(preset, today, custom if isinstance(custom, (tuple, list)) else None)
            range_ok = True
        except ValueError as exc:
            start, end, range_ok = today - timedelta(days=365), today, False
            st.warning(str(exc))
        st.caption(f'Simulating **{start:%d %b %Y} → {end:%d %b %Y}**')

    universe_all = load_universes(country)
    with filter_panel('Universe', 'Companies are ranked by approximate market capitalisation.'):
        u1, u2, u3 = st.columns([1, 1.3, 1.3])
        top_n = u1.slider('Top N per market', 10, 100, 100, step=5, key='sim_topn',
                          help='Keep the N largest companies of each selected market.')
        candidates = select_top_n(universe_all, top_n)
        sector_opts = sorted(candidates['sector'].dropna().unique())
        sectors = u2.multiselect('Sectors (empty = all)', sector_opts, key=f'sim_sectors_{country}')
        if sectors:
            candidates = candidates[candidates['sector'].isin(sectors)]
        labels = {r.yahoo: f'{r.symbol} — {r.name}' for r in candidates.itertuples()}
        excluded = u3.multiselect('Exclude stocks', list(labels), format_func=labels.get,
                                  key=f'sim_excl_{country}_{top_n}_{len(sectors)}')
        selected = candidates[~candidates['yahoo'].isin(excluded)].reset_index(drop=True)
        st.caption(f'**{len(selected)}** stocks selected'
                   + (' · ' + ', '.join(f'{MARKETS[k].exchange}: {int((selected["market"] == k).sum())}'
                                        for k in MARKETS if (selected['market'] == k).any())
                      if country == BOTH else ''))

    with filter_panel('Strategy'):
        s1, s2, s3 = st.columns([1.4, 1, 1])
        strategy_keys = list(STRATEGIES)
        pref_strategy = get_pref('strategy')
        strategy = s1.selectbox('Strategy', strategy_keys, key='sim_strategy',
                                index=strategy_keys.index(pref_strategy) if pref_strategy in strategy_keys else 0,
                                format_func=lambda k: STRATEGIES[k]['label'])
        lookback = s2.select_slider('Lookback (trading days)', LOOKBACK_OPTIONS, value=252, key='sim_lookback',
                                    help='History used to estimate each rebalance. Longer = steadier, slower to adapt.')
        rebalance = s3.selectbox('Rebalance', list(REBALANCE_STEPS), index=1, key='sim_rebalance')
        st.caption(STRATEGIES[strategy]['help'])
        x1, x2, x3 = st.columns(3)
        denoise, shrink, top_k, n_clusters = True, 0.5, 20, 6
        if STRATEGIES[strategy]['uses_cov'] and strategy != 'cluster_rp':
            denoise = x1.toggle('Ledoit-Wolf covariance shrinkage', value=True, key='sim_denoise',
                                help='Stabilises the covariance estimate — important with many stocks.')
        if strategy == 'max_sharpe':
            shrink = x2.slider('Return shrinkage', 0.0, 1.0, 0.5, 0.05, key='sim_shrink',
                               help='Pulls noisy return estimates toward the cross-sectional average.')
        if strategy == 'momentum':
            top_k = x1.slider('Stocks held (top-K)', 5, 50, 20, key='sim_topk')
        if strategy == 'cluster_rp':
            n_clusters = x1.slider('Clusters (K)', 2, 15, 6, key='sim_clusters')

    with filter_panel('Constraints & costs'):
        c1, c2, c3, c4 = st.columns(4)
        max_w = c1.slider('Max weight per stock', 1, 100, 10, format='%d%%', key='sim_maxw',
                          help='Hard cap on any single position. Long-only and fully invested.') / 100
        min_w = c2.slider('Min position size', 0.0, 5.0, 0.0, 0.25, format='%.2f%%', key='sim_minw',
                          help='Positions smaller than this are dropped and the rest rescaled.') / 100
        cost = c3.slider('Transaction cost (bps)', 0, 100, 10, key='sim_cost',
                         help='Charged on traded notional at each rebalance.')
        capital = c4.number_input('Initial capital', 1000, 1_000_000_000, 100_000, 10_000, key='sim_capital')
        d1, d2 = st.columns(2)
        rf = d1.number_input('Risk-free rate (% p.a.)', 0.0, 25.0, round(default_rf(country) * 100, 2), 0.25,
                             key=f'sim_rf_{country}',
                             help='Editable assumption used for Sharpe, Sortino and alpha.') / 100
        bench_keys = list(BENCHMARKS)
        bench = d2.selectbox('Benchmark', bench_keys, index=bench_keys.index(benchmark_for(country)),
                             format_func=lambda k: BENCHMARKS[k][0], key=f'sim_bench_{country}')

    with st.expander('Projection (Monte Carlo)'):
        m1, m2, m3, m4 = st.columns(4)
        mc_on = m1.toggle('Run projection', value=True, key='sim_mc_on')
        mc_h = m2.selectbox('Horizon', [21, 63, 126, 252], index=2, key='sim_mc_h',
                            format_func=lambda d: f'{d} days (~{d // 21} mo)', disabled=not mc_on)
        mc_n = m3.select_slider('Paths', [500, 1000, 2000, 5000, 10000], value=2000, key='sim_mc_n',
                                disabled=not mc_on)
        mc_m = m4.selectbox('Method', MC_METHODS, key='sim_mc_m', disabled=not mc_on)

    cfg = SimulationConfig(
        country=country, symbols=tuple(selected['yahoo']), start=start, end=end, strategy=strategy,
        lookback=int(lookback), rebalance=rebalance, max_weight=float(max_w), min_weight=float(min_w),
        top_k=int(top_k), n_clusters=int(n_clusters), denoise=bool(denoise), mu_shrinkage=float(shrink),
        cost_bps=float(cost), rf=float(rf), benchmark=bench, initial_capital=float(capital),
        mc_enabled=bool(mc_on), mc_horizon=int(mc_h), mc_paths=int(mc_n), mc_method=mc_m)

    # ============================================================== 2. run ==
    section('2 · Validate & run')
    issues = validate_config(cfg, today)
    blocked = has_errors(issues) or not range_ok
    with st.container(border=True):
        if not issues:
            st.success('All pre-run checks passed.', icon=':material/check_circle:')
        for i in issues:
            {'error': st.error, 'warning': st.warning, 'info': st.info}[i.level](i.message)
        r1, r2 = st.columns([1, 3], vertical_alignment='center')
        run = r1.button('Run simulation', type='primary', icon=':material/play_arrow:', width='stretch',
                        disabled=blocked, key='sim_run')
        fresh = r2.checkbox('Bypass cache (download fresh prices)', key='sim_fresh')
        if blocked:
            st.caption('Fix the errors above to enable the run.')
        progress_slot = st.empty()

    if run:
        bar = progress_slot.progress(0.0, text='Starting…')
        try:
            result, run_issues = run_simulation(
                cfg, load_universes(BOTH), force_refresh=fresh,
                progress=lambda f, msg: bar.progress(min(max(f, 0.0), 1.0), text=msg))
        except SimulationError as exc:
            progress_slot.empty()
            st.error(f'**Simulation could not run.** {exc}')
            notify(f'Simulation failed: {exc}', 'error')
        except Exception as exc:  # noqa: BLE001 - never show a raw traceback to the user
            progress_slot.empty()
            st.error(f'**Unexpected error.** {exc}')
            notify('Simulation failed unexpectedly.', 'error')
        else:
            progress_slot.empty()
            st.session_state['sim_result'] = {'result': result, 'fingerprint': cfg.fingerprint()}
            title = (f'{STRATEGIES[strategy]["label"]} · {country_label(country).split(" — ")[0]} · '
                     f'{preset}')
            log_activity('simulation', title,
                         f'{result.metrics["Total return"]:+.1%} total · Sharpe {result.metrics["Sharpe"]:.2f}')
            notify(f'Simulation finished: {title}.', 'success')
            st.toast('Simulation complete.', icon=':material/check_circle:')

    # ========================================================== 3. results ==
    section('3 · Results')
    stored = st.session_state.get('sim_result')
    if not stored:
        empty_state('No results yet', 'Configure a simulation above and press “Run simulation”. Results, '
                                      'charts and downloads appear here.')
    else:
        if stored['fingerprint'] != cfg.fingerprint():
            st.info('The controls have changed since this run. Press **Run simulation** to update the '
                    'results below.', icon=':material/info:')
        res = stored['result']
        symbol = '' if res.config.country == BOTH else MARKETS[res.config.country].currency_symbol
        st.caption(f'{STRATEGIES[res.config.strategy]["label"]} · {res.config.start} → {res.config.end} · '
                   f'{len(res.config.symbols)} stocks requested · data retrieved {res.fetched_at} UTC')
        render_results(res, symbol, res.config.country == BOTH)

with tab_live:
    section('Live market board', 'Latest available quotes for the universe selected in the Simulation tab.')
    markets_in_use = [k for k in MARKETS if (selected['market'] == k).any()] if len(selected) else []
    if not len(selected):
        empty_state('No stocks selected', 'Pick at least one stock in the Simulation tab.')
    else:
        with filter_panel('Refresh'):
            l1, l2 = st.columns(2)
            auto = l1.toggle('Auto-refresh', key='board_auto',
                             help='Re-fetches quotes on an interval. Free Yahoo data is delayed.')
            every = l2.selectbox('Every', [30, 60, 120, 300], index=1, key='board_every',
                                 format_func=lambda s: f'{s} seconds', disabled=not auto)
        render_live_board(selected, markets_in_use, auto, int(every))
