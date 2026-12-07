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
from src.data.providers import probe_connection
from src.data.secrets import KEY_NAMES, key_status
from src.data.universe_live import clear_universe_cache
from src.ui.datamode import MODES, celebrate, celebrate_enabled, set_mode
from src.ui.state import clear_sim_summary, notify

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
    mode_pref = st.selectbox('Default data mode', list(MODES), format_func=MODES.get,
                             index=list(MODES).index(get_pref('mode')), key='set_mode_pref',
                             help='Tested is the reproducible reference run; Live fetches the latest data.')
    a, b = st.columns(2)
    if a.button('Save defaults', type='primary', icon=':material/save:'):
        set_pref('country', country)
        set_pref('range', rng)
        set_pref('strategy', strategy)
        set_pref('mode', mode_pref)
        set_mode(mode_pref)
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
        n += clear_universe_cache()
        get_result.clear()
        st.cache_data.clear()
        notify(f'Cleared {n} cached market-data responses.', 'info')
        st.success(f'Cleared {n} cached responses. The next page load fetches fresh data.')

section('Data providers & API keys',
        'Keys are read from Streamlit secrets and never displayed — only whether each one is configured.')
KEY_USE = {
    'FRED_API_KEY': 'Risk-free rates, FX fallback',
    'EIA_API_KEY': 'Crude-oil spot prices (macro panel)',
    'OILPRICEAPI_API_KEY': 'Oil & gas latest prices (macro panel)',
    'POLYGON_API_KEY': 'US price gap-filler (tiny free quota)',
    'FMP_API_KEY': 'US price gap-filler (tiny free quota)',
    'ALPHAVANTAGE_API_KEY': 'US price gap-filler (≈25 requests/day)',
    'TWELVEDATA_API_KEY': 'Optional: extra global gap-filler (not yet wired)',
}
status = key_status()
with filter_panel('Provider status', 'Yahoo Finance needs no key and supplies prices, FX and company lists.'):
    for name in KEY_NAMES:
        c1, c2, c3, c4 = st.columns([2, 3, 1.2, 1.5], vertical_alignment='center')
        c1.markdown(f'`{name}`')
        c2.caption(KEY_USE.get(name, ''))
        c3.markdown(':green[configured]' if status.get(name) else ':gray[not set]')
        if name != 'TWELVEDATA_API_KEY' and c4.button('Test', key=f'probe_{name}', disabled=not status.get(name),
                                                      icon=':material/network_check:'):
            ok, msg = probe_connection(name)
            (st.success if ok else st.warning)(f'{name}: {msg}')
    st.caption('Add keys in Streamlit Cloud → App settings → Secrets (or `.streamlit/secrets.toml` locally). '
               'See `.streamlit/secrets.toml.example`.')

section('Celebrations')
with filter_panel('Feedback'):
    st.toggle('Celebrate when a simulation or sync completes', key='set_celebrate', value=celebrate_enabled(),
              on_change=lambda: st.session_state.__setitem__('ef_celebrate', st.session_state['set_celebrate']))
    if st.button('Preview celebration', icon=':material/celebration:', key='cel_preview'):
        celebrate(force=True)

section('Session')
with filter_panel('Reset'):
    if st.button('Clear last simulation summary', icon=':material/delete_sweep:', key='clear_sim_summary'):
        for k in ('sim_result', 'sim_results_both'):
            st.session_state.pop(k, None)
        clear_sim_summary()
        st.success('Cleared.')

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
