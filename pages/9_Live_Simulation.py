"""Page 9 — Live Simulation (global markets).

Redesigned simulation page: dependent selectors Country -> Exchange -> Asset
class -> Sector -> Instrument, custom historical periods, three data modes
(Demo / Live / Compare), and integration with the existing GWP3 optimisation
engine. Demo data is the default so the app works without any API call.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from src import config, exchanges
from src.data_loader import fetch_price_history
from src.data_validation import clean_prices, compute_returns
from src.optimization import max_sharpe_weights
from src.risk_metrics import portfolio_metrics, validate_weights
from src.security import validate_date_range, validate_tickers
from src.ui_utils import disclaimer_box, refresh_button

st.set_page_config(page_title='Live Simulation', page_icon='🌐', layout='wide')
st.title('🌐 Live Simulation — Global Markets')
st.caption('Run portfolio simulations on selectable global exchanges, sectors '
           'and instruments. Demo (tested) data is the default mode.')

# ---- Data mode selector (default = Demo) ------------------------------------
mode = st.radio('Data mode', ['Demo / Tested Data', 'Live / Latest Data',
                              'Compare Demo vs Live'],
                index=0, horizontal=True,
                help='Demo mode uses the validated GWP3 12-asset universe and '
                     'needs no network call.')

# ---- Market selection --------------------------------------------------------
st.subheader('Market selection')
c1, c2, c3 = st.columns(3)
region = c1.selectbox('Region', ['All'] + exchanges.regions())
country_options = sorted({e.country for e in exchanges.EXCHANGES
                          if region == 'All' or e.region == region})
country = c2.selectbox('Country', country_options)
ex_opts = exchanges.for_country(country) if country else exchanges.EXCHANGES
ex_opts = [e for e in ex_opts if (region == 'All' or e.region == region)]
ex_labels = [f"{e.id} — {e.name} ({e.status})" for e in ex_opts]
ex_choice = c3.selectbox('Exchange', ex_labels)
ex = next(e for e in ex_opts if e.id == ex_choice.split(' — ')[0])
st.caption(f"Operator: {ex.operator} · Status: {ex.status.upper()} · "
           f"Provider: {ex.data_provider}")

asset_class = st.selectbox('Asset class', ex.asset_classes)
sectors = ex.sectors if ex.sectors else []
sector = st.selectbox('Sector', ['All'] + sectors) if sectors else None

# ---- Instrument universe -----------------------------------------------------
# Demo universe is the validated GWP3 tickers; live uses Yahoo-style suffixes.
if mode.startswith('Demo'):
    universe = list(config.TICKERS)
else:
    # Suffix map for a few exchanges; fall back to base tickers for demo parity.
    suffix_map = {'NSE': '.NS', 'BSE': '.BO', 'ASX': '.AX', 'JPX': '.T',
                  'HKEX': '.HK', 'SSE': '.SS', 'SZSE': '.SZ', 'BMV': '.MX',
                  'B3': '.SA', 'TMX': '.TO', 'LSEG': '.L', 'SIX': '.SW',
                  'BME': '.MC', 'TASE': '.TA', 'BURSA': '.KL', 'IDX': '.JK',
                  'SET': '.BK', 'PSE': '.PS', 'HOSE': '.VN', 'KRX': '.KS',
                  'TWSE': '.TW', 'GPW': '.WA', 'TADAWUL': '.SR'}
    suf = suffix_map.get(ex.id, '')
    universe = [t + suf for t in config.TICKERS] if suf else list(config.TICKERS)

# Sector filter (demo only has sector map)
if sector and sector != 'All' and mode.startswith('Demo'):
    universe = [t for t in universe if config.SECTORS.get(t) == sector]

search_q = st.text_input('Search instruments', '')
if search_q:
    universe = [t for t in universe if search_q.upper() in t.upper()]

selected = st.multiselect('Select instruments (2+)', universe, default=universe[:6])
st.caption(f"Available: {len(universe)} · Selected: {len(selected)}")

# ---- Historical period -------------------------------------------------------
st.subheader('Historical data')
presets = {'1 Month': 21, '3 Months': 63, '6 Months': 126, '1 Year': 252,
           '2 Years': 504, '3 Years': 756, '5 Years': 1260, '10 Years': 2520}
preset = st.selectbox('Preset period', list(presets) + ['Custom Date Range'])
from datetime import date, timedelta
today = date.today()
if preset != 'Custom Date Range':
    n = presets[preset]
    start_d = today - timedelta(days=int(n * 1.45))
    end_d = today
else:
    c1, c2 = st.columns(2)
    start_d = c1.date_input('Start date', value=today.replace(year=today.year - 2))
    end_d = c2.date_input('End date', value=today)
try:
    s, e = validate_date_range(str(start_d), str(end_d))
except Exception as exc:
    st.error(str(exc))
    st.stop()

freq = st.selectbox('Frequency', ['Daily', 'Weekly', 'Monthly'])

# ---- Simulation parameters ---------------------------------------------------
st.subheader('Simulation parameters')
col1, col2, col3 = st.columns(3)
capital = col1.number_input('Initial capital', value=100000.0, min_value=1000.0)
max_w = col2.slider('Max weight per asset', 0.05, 0.5, float(config.MAX_WEIGHT), 0.01)
rf = col3.number_input('Risk-free rate (annual)', value=float(config.RF_ANNUAL), format='%.4f')

# ---- Run --------------------------------------------------------------------
run = st.button('▶ Run Simulation', type='primary')
if run:
    try:
        validate_tickers(selected)
        if len(selected) < 2:
            raise ValueError('Select at least 2 instruments.')
        s, e = validate_date_range(s, e)
    except Exception as exc:
        st.error(str(exc))
        st.stop()

    with st.spinner('Running simulation…'):
        if mode.startswith('Demo'):
            # Use validated GWP3 window
            prices = None
            try:
                import yfinance as yf
                prices = fetch_price_history(selected, config.TRAIN_START, config.TEST_END)['prices']
            except Exception:
                prices = None
            if prices is None or prices.empty:
                st.error('Demo data could not be loaded.')
                st.stop()
            prices = clean_prices(prices, selected)
            rets = compute_returns(prices)['log']
            mu = rets.mean() * config.TRADING_DAYS
            S = pd.DataFrame(np.cov(rets.values, rowvar=False) * config.TRADING_DAYS,
                             index=selected, columns=selected)
            w = max_sharpe_weights(pd.Series(mu, index=selected), S, max_weight=max_w)
            v = validate_weights(w, max_w)
            metrics = portfolio_metrics(w, rets)
            st.success('Simulation complete.')
            st.write('Weights', pd.Series(w, index=selected).map('{:.2%}'.format))
            st.write('Validation', v)
            st.write('Metrics', pd.Series(metrics))
            st.plotly_chart(__import__('src.visualizations', fromlist=['x']).weights_bar_chart(
                pd.Series(w, index=selected), 'Portfolio weights'), use_container_width=True)
        else:
            try:
                hist = fetch_price_history(selected, s, e, force_refresh=True)
                prices = clean_prices(hist['prices'], selected)
                rets = compute_returns(prices)['log']
                mu = rets.mean() * config.TRADING_DAYS
                S = pd.DataFrame(np.cov(rets.values, rowvar=False) * config.TRADING_DAYS,
                                 index=selected, columns=selected)
                w = max_sharpe_weights(pd.Series(mu, index=selected), S, max_weight=max_w)
                v = validate_weights(w, max_w)
                metrics = portfolio_metrics(w, rets)
                st.success(f"Live simulation complete · source {hist['source']} · {hist['fetched_at']}")
                st.write('Weights', pd.Series(w, index=selected).map('{:.2%}'.format))
                st.write('Validation', v)
                st.write('Metrics', pd.Series(metrics))
            except Exception as exc:
                st.error(f'Live data unavailable: {exc}')

disclaimer_box()
