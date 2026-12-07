"""live market dashboard and historical exploration."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from src.ui.safe import safe_csv
from src import config
from src.data.loader import DataFetchError, fetch_latest_quotes, fetch_price_history
from src.data.validation import compute_returns
from src.ui import charts as viz
from src.ui.components import filter_panel, page_header, show_chart
from src.ui.datamode import MODES, page_toolbar


page_header('market_dashboard', subtitle='Delayed/end-of-day market monitoring. Academic assignment results remain '
           'separate and use their original fixed training and test dates.')

tb = page_toolbar('market_dashboard', prefixes=('md_',))
refresh = tb.sync or tb.refresh
live_view = tb.mode in ('live', 'both')
as_of = date.today() if live_view else date.fromisoformat(config.TEST_END)
st.caption(f'Data mode: **{MODES[tb.mode]}** · history through {as_of:%d %b %Y}'
           + ('' if live_view else ' (reference window; switch to Live for the latest prices).'))
with st.spinner('Loading historical market prices…'):
    try:
        history = fetch_price_history(
            config.TICKERS, '2024-01-02', as_of.isoformat(),
            force_refresh=refresh)
        prices = history['prices'].reindex(columns=config.TICKERS).ffill().dropna(how='all')
        if prices.empty:
            raise DataFetchError('No historical price rows were returned.')
    except Exception as exc:  # noqa: BLE001
        st.error(f'Historical market data is unavailable: {exc}')
        st.info('Yahoo Finance is a best-effort public source and may rate-limit requests. '
                'Please retry later; unavailable prices are never fabricated.')
        st.stop()

quotes = None
try:
    if live_view:
        quotes = fetch_latest_quotes(config.TICKERS, force_refresh=refresh)
except Exception as exc:  # noqa: BLE001
    st.warning(f'Latest quote snapshot unavailable: {exc} Historical charts remain available.')

st.caption(f"Source: {history.get('source', config.DATA_SOURCE_LABEL)} · Retrieved "
           f"{history.get('fetched_at', 'unknown')} UTC · History: "
           f"{prices.index[0].date()} to {prices.index[-1].date()} · "
           'Prices are delayed/end-of-day, not tick-by-tick real-time.')

if quotes is not None:
    quote_frame = quotes['quotes'].set_index('Ticker').reindex(config.TICKERS).rename_axis('Ticker').reset_index()
    st.subheader('Latest available quotes')
    quote_display = quote_frame.copy()
    quote_display['Last Price'] = quote_display['Last Price'].map(lambda x: f'{x:,.2f}' if pd.notna(x) else '—')
    quote_display['Change %'] = quote_display['Change %'].map(lambda x: f'{x:+.2f}%' if pd.notna(x) else '—')
    st.dataframe(quote_display, hide_index=True, width='stretch')
    if quotes.get('failed_tickers'):
        st.caption('Unavailable quote symbols: ' + ', '.join(quotes['failed_tickers']))

    quote_assets = st.multiselect(
        'Assets for latest-session comparison', config.TICKERS,
        default=config.TICKERS[:6], key='latest_quote_assets')
    st.caption('This counts selected assets with a positive Change % in the latest available quote '
               'snapshot. The denominator includes only selected assets with an available change; '
               'for example, 0 / 6 means none of six assets with reported changes were up.')
    if quote_assets:
        quote_changes = quotes['quotes'].set_index('Ticker').reindex(quote_assets)['Change %']
        available_changes = quote_changes.dropna()
        st.metric('Selected assets up / with available quote change',
                  f'{int((available_changes > 0).sum())} / {len(available_changes)}')
        if available_changes.empty:
            st.info('No selected assets have an available quote change in this snapshot.')
    else:
        st.info('Select one or more assets to compare their latest quote changes.')

@st.fragment
def explore_history(prices: pd.DataFrame) -> None:
    """Interactive history explorer; reruns independently of the rest of the page."""
    st.subheader('Explore history')
    with filter_panel('Filters', 'Pick assets and dates; only this section re-renders.'):
        left, right, third = st.columns([1.4, 1.4, 1])
        with left:
            selected_tickers = st.multiselect('Assets', config.TICKERS, default=config.TICKERS[:6], key='market_assets')
        with right:
            date_range = st.date_input(
                'Date range', value=(prices.index[0].date(), prices.index[-1].date()),
                min_value=prices.index[0].date(), max_value=prices.index[-1].date(),
                key='market_date_range')
        with third:
            chart_type = st.radio('Price view', ['Adjusted price', 'Indexed to 100'], key='market_price_view')
    if not selected_tickers:
        st.info('Choose one or more assets to view charts.')
        return
    if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
        st.info('Select both a start date and an end date.')
        return
    start_date, end_date = date_range
    view = prices.loc[(prices.index.date >= start_date) & (prices.index.date <= end_date), selected_tickers]
    if len(view) < 2:
        st.info('Choose a range containing at least two trading days.')
        return

    if chart_type == 'Indexed to 100':
        show_chart(viz.normalized_price_chart(view, selected_tickers), key='market_normalized')
    else:
        show_chart(viz.price_chart(view, selected_tickers), key='market_prices')

    returns = compute_returns(view)['log']
    if returns.empty:
        st.info('Not enough observations in the chosen range to calculate returns.')
        return
    show_chart(viz.correlation_heatmap(returns.corr(), 'Correlation — selected assets and dates'), key='market_correlation')

    trend = pd.DataFrame({
        'Annualized return (period)': returns.mean() * 252,
        'Annualized volatility': returns.std() * 252 ** 0.5,
        'Latest price': view.iloc[-1],
        'Period change %': (view.iloc[-1] / view.iloc[0] - 1) * 100,
    })
    trend['Trend'] = trend['Period change %'].map(lambda x: '▲ Up' if x > 2 else ('▼ Down' if x < -2 else '◆ Flat'))
    st.dataframe(trend.style.format({
        'Annualized return (period)': '{:.1%}', 'Annualized volatility': '{:.1%}',
        'Latest price': '{:,.2f}', 'Period change %': '{:+.1f}%'}), width='stretch')

    with st.expander('Download selected historical prices'):
        st.download_button('Download CSV', safe_csv(view),
                           file_name='eigenfolio_market_history.csv', mime='text/csv')


explore_history(prices)
