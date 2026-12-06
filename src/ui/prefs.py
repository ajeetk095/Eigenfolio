"""User defaults kept in session state (separate from widget keys, which Streamlit
discards when a widget is not rendered on the current run)."""
from __future__ import annotations

import streamlit as st

DEFAULTS = {
    'country': 'US',
    'range': '1 year',
    'strategy': 'max_sharpe',
    'currency_view': 'local',
    'mode': 'tested',
    'base_currency': 'AUTO',
}


def get_pref(name: str):
    return st.session_state.get('ef_prefs', {}).get(name, DEFAULTS[name])


def set_pref(name: str, value) -> None:
    prefs = st.session_state.setdefault('ef_prefs', {})
    prefs[name] = value


def apply_defaults() -> None:
    """Make the saved defaults the active values (used by the toolbar's Defaults button)."""
    st.session_state.setdefault('ef_prefs', {})
    st.session_state['ef_mode'] = st.session_state['ef_prefs'].get('mode', DEFAULTS['mode'])
