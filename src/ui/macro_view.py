"""Macro & commodities context panel (FRED risk-free rates, EIA and OilPriceAPI spot prices).

Context only — these series are not fed into the portfolio maths except the risk-free rate, which
the user can apply to the simulation with one click. Every call is user-triggered so free-tier
quotas are never spent in the background.
"""
from __future__ import annotations

import streamlit as st

from ..data.fx import BASE_CURRENCIES
from ..data.providers import (EIA_SERIES, FRED_RF_SERIES, MissingKey, ProviderError, eia_spot,
                              fetch_risk_free, oilprice_latest)
from ..data.secrets import key_status
from .components import empty_state


def _missing(name: str) -> None:
    st.info(f'Add **{name}** to your Streamlit secrets to enable this panel (see README → API keys).',
            icon=':material/key:')


def render_macro_panel() -> None:
    keys = key_status()
    c1, c2, c3 = st.columns(3)
    with c1.container(border=True):
        st.markdown('**Risk-free rate (FRED)**')
        ccy = st.selectbox('Currency', [c for c in BASE_CURRENCIES if c in FRED_RF_SERIES] or ['USD'],
                           key='macro_rf_ccy')
        if st.button('Fetch latest', key='macro_rf_go', icon=':material/download:'):
            rf, src = fetch_risk_free(ccy)
            st.session_state['macro_rf'] = {'ccy': ccy, 'rf': rf, 'src': src}
        got = st.session_state.get('macro_rf')
        if got:
            st.metric(f'{got["ccy"]} risk-free', f'{got["rf"]:.2%}', help=got['src'], border=True)
            st.caption(got['src'])
            if st.button('Use in simulation', key='macro_rf_apply', icon=':material/check:'):
                st.session_state['sim_rf_override'] = {'ccy': got['ccy'], 'rf': got['rf']}
                st.toast('Risk-free rate will pre-fill the simulation.', icon=':material/check_circle:')
        if not keys.get('FRED_API_KEY'):
            st.caption('No FRED key: a clearly labelled static assumption is used.')
    with c2.container(border=True):
        st.markdown('**Crude oil — EIA spot**')
        if not keys.get('EIA_API_KEY'):
            _missing('EIA_API_KEY')
        elif st.button('Fetch EIA spot prices', key='macro_eia_go', icon=':material/download:'):
            try:
                st.session_state['macro_eia'] = eia_spot(length=400)
            except MissingKey:
                _missing('EIA_API_KEY')
            except ProviderError as exc:
                st.warning(f'EIA unavailable: {exc}')
        df = st.session_state.get('macro_eia')
        if df is not None and len(df):
            last = df.dropna(how='all').iloc[-1]
            for code, label in EIA_SERIES.items():
                if code in last and last[code] == last[code]:
                    st.metric(label, f'${last[code]:,.2f}', help=f'As of {df.index.max().date()}', border=True)
            st.line_chart(df.rename(columns=EIA_SERIES))
    with c3.container(border=True):
        st.markdown('**Oil & gas — OilPriceAPI**')
        if not keys.get('OILPRICEAPI_API_KEY'):
            _missing('OILPRICEAPI_API_KEY')
        elif st.button('Fetch latest prices', key='macro_oil_go', icon=':material/download:'):
            try:
                st.session_state['macro_oil'] = oilprice_latest()
            except ProviderError as exc:
                st.warning(f'OilPriceAPI unavailable: {exc}')
        oil = st.session_state.get('macro_oil')
        if oil is not None and len(oil):
            st.dataframe(oil, hide_index=True, width='stretch')
            st.caption('Free plan is limited (~50 requests/day); this panel only calls on click.')
    if not any(keys.values()):
        empty_state('No data-provider keys configured',
                    'Prices, FX and company lists work without any key. Keys add macro, commodity and '
                    'gap-fill data — see Settings → Data providers.')
