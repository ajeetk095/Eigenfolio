"""Live Simulation — run the portfolio model on 48 exchanges / venues, any country, sector or company.

Flow:  Header → Toolbar (mode, refresh, sync, reset, clear, defaults) → 1 Scope (markets, universe, period)
       → 2 Strategy → 3 Validate & run → 4 Results (auto-updated entries).
Extra tabs: Live market board, Macro & commodities, Markets directory.

Data modes:  Tested = reproducible reference run (bundled universes, window ending 31 Jul 2025);
Live = latest data and live company lists; Both = same selection run on both windows, compared.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from src import config
from src.data import providers
from src.data.custom import CustomDataError, custom_universe, parse_price_csv
from src.data.demo import DEMO_LABEL, fetch_demo_history
from src.data.fx import BASE_CURRENCIES, currency_symbol, resolve_base_currency
from src.data.loader import DataFetchError, fetch_price_history_partial
from src.data.markets import BY_ID, REGIONS, VENUES, all_countries, major_currency, venues_in, venue_status
from src.data.secrets import key_status
from src.data.universe import BENCHMARKS, BOTH, load_universes
from src.data.universe_live import filter_universe, load_venues
from src.simulation.models import (LOOKBACK_OPTIONS, MC_METHODS, REBALANCE_STEPS, STRATEGIES,
                                   SimulationConfig, SimulationError)
from src.simulation.ranges import DEFAULT_PRESET, PRESETS, resolve_range
from src.simulation.service import run_simulation
from src.simulation.validation import MAX_ASSETS, has_errors, validate_config
from src.ui import charts
from src.ui.components import empty_state, filter_panel, page_header, section, show_chart
from src.ui.datamode import MODES, celebrate, page_toolbar
from src.ui.macro_view import render_macro_panel
from src.ui.prefs import get_pref
from src.ui.simulation_view import render_results, render_venue_board
from src.ui.state import log_activity, notify, set_sim_summary

page_header('live_simulation')

today = date.today()
REF_END = date.fromisoformat(config.TEST_END)           # end of the reference (tested) window
COVERAGE_ICON = {'full': '🟢', 'partial': '🟡', 'none': '⚪'}
EXTRA_CCY = ['AED', 'SAR', 'EGP', 'NGN', 'MAD', 'KZT', 'VND', 'PEN', 'COP', 'CLP', 'MYR', 'TRY', 'ZAR',
             'KRW', 'TWD', 'IDR', 'THB', 'PLN', 'ILS', 'MXN', 'KWD', 'QAR', 'PHP', 'SEK', 'NOK', 'DKK', 'NZD']
OLD_PREF_TO_VENUES = {'US': ['NASDAQ'], 'IN': ['NSE'], 'BOTH': ['NASDAQ', 'NSE']}


def _keep_valid(key: str, options) -> None:
    """Drop stale selections so a multiselect never receives values that are not options."""
    if key in st.session_state and isinstance(st.session_state[key], list):
        st.session_state[key] = [v for v in st.session_state[key] if v in options]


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

tb = page_toolbar('live_simulation', show=('mode', 'refresh', 'sync', 'reset', 'clear', 'defaults'),
                  prefixes=('sim_', 'board_', 'macro_'),
                  clear_keys=('sim_result', 'sim_results_both', 'ef_sim_summary'))
mode = tb.mode
keys_present = key_status()

# Tabs report which one is open, so the board (network quotes), macro panel and directory are built only
# when viewed — the simulation tab alone is rendered on every interaction.
tab_sim, tab_live, tab_macro, tab_dir = st.tabs(
    ['Simulation', 'Live market board', 'Macro & commodities', 'Markets directory'],
    key='sim_tabs', on_change='rerun')

with tab_sim:
    # ---- quick bar: time range + Run; a floating Run button stays visible while scrolling ------------------------------
    st.markdown("""<style>.st-key-sim_runbar{padding:.5rem .75rem;border:1px solid rgba(128,128,128,.35);
    border-radius:.75rem}.st-key-sim_fab{position:fixed;right:1.5rem;bottom:1.25rem;z-index:1000;width:auto;
    box-shadow:0 4px 14px rgba(0,0,0,.25);border-radius:.6rem}</style>""", unsafe_allow_html=True)
    runbar = st.container(key='sim_runbar')
    with runbar:
        qb1, qb2, qb3 = st.columns([1.3, 2.6, 1.3], vertical_alignment='center')
        _presets = list(PRESETS)
        _pref_range = get_pref('range') if get_pref('range') in _presets else DEFAULT_PRESET
        preset = qb1.selectbox('Time range', _presets, index=_presets.index(_pref_range), key='sim_range',
                               help='Simulated window. Earlier prices are also downloaded for the strategy lookback.')
        c_start = c_end = None
        if preset == 'Custom':
            _a = min(REF_END, today) if mode == 'tested' else today
            d1, d2, _d3 = st.columns([1, 1, 2], vertical_alignment='bottom')
            c_start = d1.date_input('Start date', value=_a - timedelta(days=365), min_value=date(2000, 1, 1),
                                    max_value=today, key='sim_start_date', format='YYYY-MM-DD',
                                    help='First day of the simulated window.')
            c_end = d2.date_input('End date', value=_a, min_value=date(2000, 1, 1), max_value=today,
                                  key='sim_end_date', format='YYYY-MM-DD',
                                  help='Last day of the simulated window (not after today).')
            _d3.caption('Pick any start and end date between 2000 and today. The strategy lookback is '
                        'downloaded before the start date.')
    # ============================================================ 1. scope ==
    section('1 · Scope', 'Choose data source, markets, companies and period. Nothing runs until you press '
                         '“Run simulation”.')
    with filter_panel('Data source'):
        d1, d2, d3 = st.columns([1.6, 1.2, 1.2])
        source = d1.radio('Price data', ['live', 'demo'], horizontal=True, key='sim_source',
                          format_func={'live': 'Live market data (Yahoo Finance)', 'demo': 'Synthetic demo'}.get,
                          help='Live = real prices downloaded now. Synthetic = generated offline data, always '
                               'labelled, never market prices.')
        demo = source == 'demo'
        fresh = d2.checkbox('Bypass cache (download fresh prices)', key='sim_fresh') or tb.sync
        gap = d3.toggle('Fill US gaps from other providers', key='sim_gap',
                        value=any(keys_present.get(k) for k in ('POLYGON_API_KEY', 'FMP_API_KEY',
                                                                 'ALPHAVANTAGE_API_KEY')),
                        help='Uses your Polygon / FMP / Alpha Vantage keys for a few US symbols Yahoo '
                             'misses (free tiers are tiny, so at most 8 symbols per run).')
        if demo:
            st.warning(f'{DEMO_LABEL}. Results are illustrative only.', icon=':material/science:')
        else:
            if st.button('Check live data connection', key='sim_check', icon=':material/network_check:',
                         help='Downloads the last few days of SPY to prove live prices are reachable.'):
                try:
                    got = fetch_price_history_partial(['SPY'], (today - timedelta(days=12)).isoformat(),
                                                      today.isoformat(), force_refresh=True)
                    last = got['prices']['SPY'].dropna()
                    st.success(f'Live prices reachable — SPY closed {last.iloc[-1]:,.2f} on {last.index[-1]:%d %b %Y} '
                               f'(source: {got["source"]}).', icon=':material/check_circle:')
                except Exception as exc:  # noqa: BLE001
                    st.error(f'Live prices are not reachable from this server: {exc}. Check the network or '
                             'switch Price data to Synthetic demo.', icon=':material/error:')
        if demo:
            pass
        elif mode == 'tested':
            st.caption(f'**Tested** — bundled company snapshots and a reference window ending {REF_END:%d %b %Y}. '
                       'Prices are still downloaded from Yahoo Finance; switch to Live for today’s lists and window.')
        elif mode == 'live':
            st.caption('**Live** — company lists from Yahoo’s exchange screener (cached 24 h) and a window ending today.')
        else:
            st.caption('**Both** — the same selection and settings run on the reference window and on the latest '
                       'window, then compared.')

    with filter_panel('Markets', '48 exchanges and venues. 🟢 full coverage 🟡 partial ⚪ no free source '
                                 '(upload your own prices below).'):
        m1, m2 = st.columns(2)
        regions = m1.multiselect('Region', list(REGIONS), key='sim_regions',
                                 help='Optional filter that narrows the country and market lists.')
        country_opts = all_countries(regions or None)
        _keep_valid('sim_countries', country_opts)
        countries = m2.multiselect('Country', country_opts, key='sim_countries',
                                   help='Optional filter that narrows the market list.')
        venue_opts = [v.id for v in venues_in(regions or None, countries or None)]
        if 'sim_venues' not in st.session_state:
            st.session_state['sim_venues'] = OLD_PREF_TO_VENUES.get(get_pref('country'), ['NASDAQ'])
        _keep_valid('sim_venues', venue_opts)
        venue_ids = st.multiselect(
            'Markets / exchanges', venue_opts, key='sim_venues',
            format_func=lambda i: f'{COVERAGE_ICON[BY_ID[i].coverage]} {BY_ID[i].short} — {", ".join(BY_ID[i].countries)}',
            help='Equities, futures or both, depending on the venue.')
        chosen = [BY_ID[i] for i in venue_ids]
        for v in chosen:
            if v.coverage == 'none' or v.note:
                st.caption(f'**{v.short}:** {v.note or "No free data source — use Custom prices below."}')
        if len(chosen) > 12 and mode != 'tested':
            st.warning('Loading many markets live can take several minutes (Yahoo is paged 250 rows at a time).')

    # ---- universe ------------------------------------------------------------------------------
    use_live_lists = mode != 'tested' and not demo
    ukey = (tuple(sorted(venue_ids)), 'live' if use_live_lists else 'reference')
    stored = st.session_state.get('sim_universe')
    load_clicked = False
    if use_live_lists:
        load_clicked = st.button('Load live company lists', key='sim_load', icon=':material/cloud_download:',
                                 help='Fetch every listed company for the selected markets.',
                                 disabled=not venue_ids) or (tb.sync and bool(venue_ids))
    if venue_ids and ((stored is None or stored['key'] != ukey) and not use_live_lists or load_clicked):
        bar = st.progress(0.0, text='Loading companies…')
        try:
            frame, statuses = load_venues(list(venue_ids), 'live' if use_live_lists else 'reference',
                                          force=load_clicked and tb.sync,
                                          progress=lambda f, m: bar.progress(min(max(f, 0.0), 1.0), text=m))
            st.session_state['sim_universe'] = {'key': ukey, 'df': frame, 'status': statuses,
                                                'at': datetime.now(timezone.utc).strftime('%H:%M UTC')}
            stored = st.session_state['sim_universe']
        finally:
            bar.empty()
    if stored and stored['key'] == ukey:
        universe_df, statuses, preview = stored['df'], stored['status'], False
    else:                                                # live mode before "Load": bundled preview
        universe_df, statuses = (load_venues(list(venue_ids), 'reference') if venue_ids
                                 else (pd.DataFrame(), []))
        preview = True
        if use_live_lists and venue_ids:
            st.info('Showing the bundled snapshot. Press **Load live company lists** to fetch every listed '
                    'company for the selected markets.', icon=':material/info:')
    if statuses:
        with st.expander('Where each market’s company list came from'):
            st.dataframe(pd.DataFrame([{'Market': BY_ID[s.venue].short, 'Source': s.source, 'Companies': s.rows,
                                        'Note': s.message} for s in statuses]), hide_index=True, width='stretch')

    # ---- custom upload ---------------------------------------------------------------------------
    custom_prices = None
    with st.expander('Custom prices — for venues with no free source (ADX, DFM, MCX, DCE, ZCE, SHFE, …)'):
        st.caption('CSV: a Date column plus one price column per instrument, all in one currency. '
                   'Up to 300 columns, 5 MB.')
        up = st.file_uploader('Price file (CSV)', type=['csv'], key='sim_csv')
        ccy_opts = sorted(set(BASE_CURRENCIES + EXTRA_CCY))
        csv_ccy = st.selectbox('Currency of the uploaded prices', ccy_opts, key='sim_csv_ccy')
        if up is not None:
            try:
                custom_prices, csv_notes = parse_price_csv(up.getvalue())
                for n in csv_notes:
                    st.caption(n)
                st.success(f'{custom_prices.shape[1]} instruments · {custom_prices.index[0]:%Y-%m-%d} → '
                           f'{custom_prices.index[-1]:%Y-%m-%d}')
            except CustomDataError as exc:
                st.error(str(exc))
        use_csv = st.toggle('Simulate on the uploaded prices', key='sim_use_csv', disabled=custom_prices is None)
    use_csv = bool(use_csv and custom_prices is not None)
    if use_csv:
        universe_df = custom_universe(custom_prices, csv_ccy)

    # ---- filters ---------------------------------------------------------------------------------
    with filter_panel('Companies', 'Filter by sector, rank or name; or pick exact companies.'):
        if not len(universe_df):
            st.caption('No companies available for the selected markets. Choose another market or upload prices.')
            selected = universe_df
        else:
            f1, f2, f3, f4 = st.columns([1, 1.3, 1, 1.3])
            sector_opts = sorted(universe_df['sector'].dropna().unique())
            _keep_valid('sim_sectors', sector_opts)
            sectors = f1.multiselect('Sector', sector_opts, key='sim_sectors', help='Empty = all sectors.')
            ac_opts = sorted(universe_df['asset_class'].dropna().unique())
            _keep_valid('sim_assets', ac_opts)
            assets = f2.multiselect('Asset class', ac_opts, key='sim_assets', help='Empty = all.') if len(ac_opts) > 1 else []
            top_n = f3.number_input('Top N per market', 5, 1000, 100, 5, key='sim_topn',
                                    help='Largest N companies of each market (by market capitalisation).')
            search = f4.text_input('Search name / symbol', key='sim_search')
            cand = filter_universe(universe_df, countries=countries or None, sectors=sectors or None,
                                   asset_classes=assets or None, top_n_per_venue=int(top_n) if not use_csv else None,
                                   search=search)
            labels = {r.yahoo: f'{r.symbol} — {r.name} ({r.market})' for r in cand.head(2000).itertuples()}
            g1, g2 = st.columns(2)
            _keep_valid('sim_include', list(labels))
            include = g1.multiselect('Only these companies (empty = all filtered)', list(labels),
                                     format_func=labels.get, key='sim_include')
            _keep_valid('sim_exclude', list(labels))
            exclude = g2.multiselect('Exclude companies', list(labels), format_func=labels.get, key='sim_exclude')
            selected = cand[cand['yahoo'].isin(include)] if include else cand
            selected = selected[~selected['yahoo'].isin(exclude)].drop_duplicates('yahoo').reset_index(drop=True)
            by_mkt = selected.groupby('market').size().sort_values(ascending=False)
            st.caption(f'**{len(selected)}** instruments selected (max {MAX_ASSETS})'
                       + (' · ' + ', '.join(f'{k}: {v}' for k, v in by_mkt.head(6).items()) if len(by_mkt) else ''))
            if preview is False and len(cand) > 0:
                with st.expander('Preview selection'):
                    st.dataframe(selected[['market', 'symbol', 'name', 'sector', 'currency', 'asset_class']].head(500),
                                 hide_index=True, width='stretch')

    # ---- period ----------------------------------------------------------------------------------
    anchor_live, anchor_ref = today, min(REF_END, today)
    anchor = anchor_ref if mode == 'tested' else anchor_live
    with filter_panel('Time range', 'Pick the preset in the bar at the top; choose “Custom” for exact dates.'):
        a, b = st.columns([1, 1])
        custom = None
        if preset == 'Custom':
            custom = (c_start, c_end)
        try:
            cust = custom if isinstance(custom, (tuple, list)) else None
            start, end = resolve_range(preset, anchor, cust)
            range_ok = True
            if mode == 'both' and preset != 'Custom':
                start_ref, end_ref = resolve_range(preset, anchor_ref)
            else:
                start_ref, end_ref = start, end
        except ValueError as exc:
            start, end, range_ok = anchor - timedelta(days=365), anchor, False
            start_ref, end_ref = start, end
            st.warning(str(exc))
        if mode == 'both' and preset != 'Custom':
            st.caption(f'Tested window **{start_ref:%d %b %Y} → {end_ref:%d %b %Y}** · '
                       f'Live window **{start:%d %b %Y} → {end:%d %b %Y}**')
        else:
            st.caption(f'Simulating **{start:%d %b %Y} → {end:%d %b %Y}**')

    # ========================================================= 2. strategy ==
    section('2 · Strategy & assumptions')
    with filter_panel('Strategy'):
        s1, s2, s3 = st.columns([1.4, 1, 1])
        strategy_keys = list(STRATEGIES)
        pref_strategy = get_pref('strategy')
        strategy = s1.selectbox('Strategy', strategy_keys, key='sim_strategy',
                                index=strategy_keys.index(pref_strategy) if pref_strategy in strategy_keys else 0,
                                format_func=lambda k: STRATEGIES[k]['label'])
        lookback = s2.select_slider('Lookback (trading days)', LOOKBACK_OPTIONS, value=252, key='sim_lookback',
                                    help='History used to estimate each rebalance.')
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

    with filter_panel('Currency, benchmark & risk-free rate',
                      'Mixed-currency selections are converted to one base currency at daily FX rates.'):
        quote_ccys = list(selected['currency']) if len(selected) else []
        q1, q2, q3 = st.columns(3)
        base_sel = q1.selectbox('Base currency', ['AUTO'] + BASE_CURRENCIES, key='sim_base',
                                help='AUTO = the local currency when every stock shares one, else USD.')
        base_ccy = csv_ccy if use_csv else resolve_base_currency(base_sel, quote_ccys)
        bench_opts = {'NONE': 'No benchmark'}
        bench_ccy_of = {'NONE': ''}
        for v in chosen:
            if v.benchmark:
                bench_opts.setdefault(v.benchmark, f'{v.short} index ({v.benchmark})')
                bench_ccy_of.setdefault(v.benchmark, v.currency)
        legacy_ccy = {'NDX': 'USD', 'SPX': 'USD', 'NIFTY50': 'INR', 'NIFTY100': 'INR'}
        for k, (lab, sym, _fb) in BENCHMARKS.items():
            if k != 'NONE' and sym not in bench_opts:
                bench_opts.setdefault(k, lab)
                bench_ccy_of.setdefault(k, legacy_ccy.get(k, 'USD'))
        _keep_valid('sim_bench_list', list(bench_opts))
        default_bench = next((v.benchmark for v in chosen if v.benchmark), 'NONE') if not use_csv else 'NONE'
        if st.session_state.get('sim_bench') not in bench_opts:
            st.session_state['sim_bench'] = default_bench
        bench = q2.selectbox('Benchmark', list(bench_opts), format_func=bench_opts.get, key='sim_bench',
                             disabled=use_csv, help='Converted to the base currency like the stocks. '
                                                    'Not available for uploaded prices.')
        rf_key = f'sim_rf_{base_ccy}'
        override = st.session_state.pop('sim_rf_override', None)
        if override and override['ccy'] == base_ccy:
            st.session_state[rf_key] = round(override['rf'] * 100, 2)
        rf_default = round(providers.default_risk_free(major_currency(base_ccy)) * 100, 2)

        def _fetch_rf() -> None:
            rate, src = providers.fetch_risk_free(major_currency(base_ccy))
            st.session_state[rf_key] = round(rate * 100, 2)
            st.session_state['sim_rf_src'] = src

        rf = q3.number_input('Risk-free rate (% p.a.)', 0.0, 25.0, rf_default, 0.05, key=rf_key,
                             help='Used for Sharpe, Sortino and alpha. Editable.') / 100
        q3.button('Fetch latest (FRED)', key='sim_rf_fetch', on_click=_fetch_rf, icon=':material/download:',
                  help='Uses your FRED key when configured; otherwise a labelled static assumption.')
        if st.session_state.get('sim_rf_src'):
            q3.caption(st.session_state['sim_rf_src'])

    with filter_panel('Constraints & costs'):
        c1, c2, c3, c4 = st.columns(4)
        max_w = c1.slider('Max weight per stock', 1, 100, 10, format='%d%%', key='sim_maxw',
                          help='Hard cap on any single position. Long-only and fully invested.') / 100
        min_w = c2.slider('Min position size', 0.0, 5.0, 0.0, 0.25, format='%.2f%%', key='sim_minw',
                          help='Positions smaller than this are dropped and the rest rescaled.') / 100
        cost = c3.slider('Transaction cost (bps)', 0, 100, 10, key='sim_cost',
                         help='Charged on traded notional at each rebalance.')
        capital = c4.number_input(f'Initial capital ({base_ccy})', 1000, 1_000_000_000, 100_000, 10_000,
                                  key='sim_capital')

    with st.expander('Projection (Monte Carlo)'):
        m1_, m2_, m3_, m4_ = st.columns(4)
        mc_on = m1_.toggle('Run projection', value=True, key='sim_mc_on')
        mc_h = m2_.selectbox('Horizon', [21, 63, 126, 252], index=2, key='sim_mc_h',
                             format_func=lambda d: f'{d} days (~{d // 21} mo)', disabled=not mc_on)
        mc_n = m3_.select_slider('Paths', [500, 1000, 2000, 5000, 10000], value=2000, key='sim_mc_n',
                                 disabled=not mc_on)
        mc_m = m4_.selectbox('Method', MC_METHODS, key='sim_mc_m', disabled=not mc_on)

    data_label = 'custom' if use_csv else ('demo' if demo else ('live' if mode == 'live' else 'reference'))

    def make_cfg(s: date, e: date, label: str) -> SimulationConfig:
        return SimulationConfig(
            country='GLOBAL', symbols=tuple(selected['yahoo']) if len(selected) else (), start=s, end=e,
            strategy=strategy, lookback=int(lookback), rebalance=rebalance, max_weight=float(max_w),
            min_weight=float(min_w), top_k=int(top_k), n_clusters=int(n_clusters), denoise=bool(denoise),
            mu_shrinkage=float(shrink), cost_bps=float(cost), rf=float(rf), benchmark=bench,
            initial_capital=float(capital), mc_enabled=bool(mc_on), mc_horizon=int(mc_h), mc_paths=int(mc_n),
            mc_method=mc_m, venues=tuple(venue_ids), base_currency=base_ccy,
            benchmark_currency=bench_ccy_of.get(bench, '') if not use_csv else '', data_mode=label)

    plan = ([('tested', start_ref, end_ref), ('live', start, end)] if mode == 'both'
            else [(mode if not (demo or use_csv) else data_label, start, end)])
    cfgs = [(lab, make_cfg(s, e, 'reference' if lab == 'tested' else ('live' if lab == 'live' else data_label)))
            for lab, s, e in plan]
    cfg = cfgs[-1][1]

    # ========================================================== 3. run ==
    section('3 · Validate & run')
    issues = []
    for lab, c in cfgs:
        for i in validate_config(c, today):
            if i not in issues:
                issues.append(i)
    blocked = has_errors(issues) or not range_ok
    with st.container(border=True):
        if not issues:
            st.success('All pre-run checks passed.', icon=':material/check_circle:')
        for i in issues:
            {'error': st.error, 'warning': st.warning, 'info': st.info}[i.level](i.message)
        r1, r2 = st.columns([1, 3], vertical_alignment='center')
        run = r1.button('Run simulation', type='primary', icon=':material/play_arrow:', width='stretch',
                        disabled=blocked, key='sim_run')
        with runbar:
            run_top = qb3.button('Run simulation', type='primary', icon=':material/play_arrow:',
                                 width='stretch', disabled=blocked, key='sim_run_top',
                                 help='Runs with the settings below (same as the button in step 3).')
            _u = st.session_state.get('sim_universe')
            qb2.caption(f'**{len(selected)}** instruments · {", ".join(BY_ID[v].short for v in venue_ids[:4])}'
                        f'{"…" if len(venue_ids) > 4 else ""} · {start:%d %b %Y} → {end:%d %b %Y} · base {base_ccy} · '
                        f'{STRATEGIES[strategy]["label"]} · '
                        + ('synthetic demo' if demo else 'uploaded prices' if use_csv else
                           f'live lists loaded {_u["at"]}' if (use_live_lists and _u and _u["key"] == ukey) else
                           'press “Load live company lists” in Markets' if use_live_lists else 'bundled lists')
                        + (' · ⚠ fix the checks in step 3' if blocked else ''))
        with st.container(key='sim_fab'):
            run_fab = st.button('Run simulation', type='primary', icon=':material/play_arrow:',
                                disabled=blocked, key='sim_run_fab', help='Run with the current settings')
        run = run or run_top or run_fab
        r2.caption(f'{len(selected)} instruments · base currency {base_ccy} · '
                   f'{"synthetic demo data" if demo else "uploaded prices" if use_csv else "live Yahoo Finance prices"}')
        progress_slot = st.empty()

    if run:
        bar = progress_slot.progress(0.0, text='Starting…')
        results: dict[str, object] = {}
        try:
            for n, (lab, c) in enumerate(cfgs):
                lo, hi = n / len(cfgs), (n + 1) / len(cfgs)
                cb = (lambda f, msg, lo=lo, hi=hi: bar.progress(min(max(lo + (hi - lo) * f, 0.0), 1.0), text=msg))
                kw = {}
                if demo:
                    kw['fetcher'] = fetch_demo_history
                    kw['price_source'] = DEMO_LABEL
                if use_csv:
                    kw['prices_override'] = custom_prices
                    kw['price_source'] = 'Custom uploaded prices'
                if gap and not demo and not use_csv:
                    kw['gap_filler'] = providers.fill_us_gaps
                res, _ = run_simulation(c, selected, force_refresh=fresh, progress=cb, **kw)
                results[lab] = res
        except SimulationError as exc:
            progress_slot.empty()
            st.error(f'**Simulation could not run.** {exc}')
            notify(f'Simulation failed: {exc}', 'error')
        except Exception as exc:  # noqa: BLE001 - never show a raw traceback to the user
            progress_slot.empty()
            st.error(f'**Unexpected error.** {type(exc).__name__}: {exc}')
            notify('Simulation failed unexpectedly.', 'error')
        else:
            progress_slot.empty()
            primary = results.get('live') or next(iter(results.values()))
            st.session_state['sim_result'] = {'result': primary, 'fingerprint': '|'.join(c.fingerprint() for _, c in cfgs)}
            if mode == 'both':
                st.session_state['sim_results_both'] = results
            else:
                st.session_state.pop('sim_results_both', None)
            m = primary.metrics
            title = f'{STRATEGIES[strategy]["label"]} · {", ".join(BY_ID[v].short for v in venue_ids[:3])}' \
                    f'{"…" if len(venue_ids) > 3 else ""} · {preset}'
            log_activity('simulation', title, f'{m["Total return"]:+.1%} total · Sharpe {m["Sharpe"]:.2f}')
            set_sim_summary({
                'title': title, 'mode': MODES.get(mode, mode), 'data': data_label, 'base': primary.base_currency,
                'period': f'{primary.config.start} → {primary.config.end}', 'n': len(primary.config.symbols),
                'total_return': m['Total return'], 'sharpe': m['Sharpe'], 'max_drawdown': m['Max Drawdown'],
                'vol': m['Ann. Vol'], 'held': int(len(primary.final_weights)),
                'top': [(k, float(v)) for k, v in primary.final_weights.head(5).items()],
                'at': datetime.now().strftime('%d %b %H:%M')})
            notify(f'Simulation finished: {title}.', 'success')
            st.toast('Simulation complete.', icon=':material/check_circle:')
            celebrate()

    # ======================================================== 4. results ==
    section('4 · Results')
    stored_res = st.session_state.get('sim_result')
    both = st.session_state.get('sim_results_both')
    if not stored_res:
        empty_state('No results yet', 'Configure a simulation above and press “Run simulation”. Results, '
                                      'charts and downloads appear here.')
    else:
        if stored_res['fingerprint'] != '|'.join(c.fingerprint() for _, c in cfgs):
            st.info('The controls have changed since this run. Press **Run simulation** to update the '
                    'results below.', icon=':material/info:')
        res = stored_res['result']
        if both:
            rows = {}
            for lab, r in both.items():
                m = r.metrics
                rows[f'{MODES[lab]} · {r.config.start} → {r.config.end}'] = {
                    'Total return': m['Total return'], 'CAGR': m['CAGR'], 'Sharpe': m['Sharpe'],
                    'Max drawdown': m['Max Drawdown'], 'Volatility': m['Ann. Vol']}
            with st.container(border=True):
                st.markdown('**Tested vs live — same selection, two windows**')
                st.dataframe(pd.DataFrame(rows).T.style.format({'Total return': '{:+.2%}', 'CAGR': '{:+.2%}',
                                                                'Sharpe': '{:.2f}', 'Max drawdown': '{:.2%}',
                                                                'Volatility': '{:.2%}'}), width='stretch')
            view = st.segmented_control('Show details for', list(both), default='live', format_func=MODES.get,
                                        key='sim_view') or 'live'
            res = both[view]
        sym = currency_symbol(res.base_currency)
        st.caption(f'{STRATEGIES[res.config.strategy]["label"]} · {res.config.start} → {res.config.end} · '
                   f'{len(res.config.symbols)} instruments requested · base currency {res.base_currency} · '
                   f'data: {res.source or "n/a"} · last simulated day {res.equity.index[-1]:%d %b %Y} · '
                   f'retrieved {res.fetched_at} UTC')
        if res.config.data_mode == 'demo':
            st.warning(f'{DEMO_LABEL}.', icon=':material/science:')
        for n in res.notes:
            st.info(n, icon=':material/currency_exchange:')
        render_results(res, sym, False)
        # ---- entries that update automatically from this run ------------------------------------
        with st.expander('Selection updated from this simulation', expanded=True):
            stats = res.asset_stats.copy()
            held = stats[stats['Latest weight'] > 1e-6]
            st.caption(f'{len(held)} positions held of {len(stats)} usable instruments. Home, Risk Analytics and '
                       'Investment Insights also show this run.')
            st.dataframe(held[['Company', 'Sector', 'Last price', 'Period return', 'Ann. vol', 'Latest weight']]
                         .style.format({'Last price': '{:,.2f}', 'Period return': '{:+.1%}', 'Ann. vol': '{:.1%}',
                                        'Latest weight': '{:.1%}'}), width='stretch')

            def _use_held() -> None:
                st.session_state['sim_include'] = list(held.index)

            st.button('Use held positions as the selection', key='sim_use_held', on_click=_use_held,
                      icon=':material/filter_alt:')

with tab_live:
    if tab_live.open:
        section('Live market board', 'Latest available quotes (each in its own currency) for the markets selected '
                                     'in the Simulation tab.')
        board_u = selected if len(selected) else pd.DataFrame()
        if not len(board_u):
            empty_state('No stocks selected', 'Pick at least one market and company in the Simulation tab.')
        elif demo or use_csv:
            empty_state('Live quotes unavailable', 'The board shows Yahoo quotes; turn off demo / custom data to use it.')
        else:
            with filter_panel('Refresh'):
                l1, l2 = st.columns(2)
                auto = l1.toggle('Auto-refresh', key='board_auto',
                                 help='Re-fetches quotes on an interval. Free Yahoo data is delayed.')
                every = l2.selectbox('Every', [30, 60, 120, 300], index=1, key='board_every',
                                     format_func=lambda s: f'{s} seconds', disabled=not auto)
            render_venue_board(board_u, auto, int(every))

with tab_macro:
    if tab_macro.open:
        section('Macro & commodities', 'Context from your configured providers. Calls happen only when you click.')
        render_macro_panel()

with tab_dir:
    if tab_dir.open:
        section('Markets directory', 'All 48 supported exchanges and venues.')
        rows = []
        for v in VENUES:
            s = venue_status(v)
            rows.append({'#': v.n, 'Market': v.short, 'Name': v.name, 'Region': v.region,
                         'Countries': ', '.join(v.countries), 'Currency': v.currency, 'Type': v.kind,
                         'Free data': {'full': 'Full', 'partial': 'Partial', 'none': 'Upload CSV'}[v.coverage],
                         'Status': s['label'], 'Local time': s['local_time'], 'Note': v.note})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')
        st.caption('Open/closed is approximate (holidays not modelled). "Upload CSV" venues have no free public '
                   'price source — supply your own prices in the Simulation tab.')
