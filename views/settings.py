"""Defaults, data cache and data-source information."""
from __future__ import annotations

import streamlit as st

from src import __version__, config
from src.data.loader import CACHE_TTL_SECONDS, clear_provider_cache
from src.data.universe import (COUNTRY_OPTIONS, country_label, load_universe,
                               universe_meta, MARKETS)
from src.simulation.models import STRATEGIES
from src.simulation.ranges import PRESETS
from src.ui.cache import get_result
from src.ui.components import filter_panel, page_header, section
from src.ui.prefs import DEFAULTS, get_pref, set_pref
from src.ui.state import notify

page_header('settings')

section('Simulation defaults', 'Used to pre-fill the Live Simulation page for this session.')
with filter_panel('Defaults'):
    c1, c2, c3 = st.columns(3)
    country = c1.selectbox('Default market', COUNTRY_OPTIONS, format_func=country_label,
                           index=COUNTRY_OPTIONS.index(get_pref('country')))
    presets = [p for p in PRESETS if p != 'Custom']
    rng = c2.selectbox('Default time range', presets, index=presets.index(get_pref('range')))
    strategy = c3.selectbox('Default strategy', list(STRATEGIES),
                            format_func=lambda k: STRATEGIES[k]['label'],
                            index=list(STRATEGIES).index(get_pref('strategy')))
    a, b = st.columns(2)
    if a.button('Save defaults', type='primary', icon=':material/save:'):
        set_pref('country', country); set_pref('range', rng); set_pref('strategy', strategy)
        st.toast('Defaults saved for this session.', icon=':material/check_circle:')
    if b.button('Reset to factory defaults', icon=':material/restart_alt:'):
        for k, v in DEFAULTS.items():
            set_pref(k, v)
        st.toast('Defaults reset.', icon=':material/check_circle:')
        st.rerun()

section('Data cache', f'Market data is cached for {CACHE_TTL_SECONDS // 3600} hours to keep pages fast '
                      'and respect provider limits.')
with filter_panel('Cache controls'):
    if st.button('Clear cached market data', icon=':material/delete_sweep:'):
        n = clear_provider_cache()
        get_result.clear()
        st.cache_data.clear()
        notify(f'Cleared {n} cached market-data responses.', 'info')
        st.success(f'Cleared {n} cached responses. The next page load fetches fresh data.')

section('Data sources & universes')
st.markdown(f'**Prices:** {config.DATA_SOURCE_LABEL}')
meta = universe_meta()
for key, m in MARKETS.items():
    info = meta.get(key, {})
    with st.expander(f"{m.flag} {m.universe_name} — {len(load_universe(key))} companies · as of {info.get('as_of', 'n/a')}"):
        st.markdown(info.get('definition', ''))
        st.caption('Sources: ' + '; '.join(info.get('sources', [])))
        if info.get('note'):
            st.caption(info['note'])

section('About this build')
st.markdown(f'Eigenfolio **v{__version__}** · Streamlit {st.__version__}')
