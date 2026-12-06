"""Cached accessors shared by pages (model result, price history, live quotes)."""
from __future__ import annotations

import streamlit as st

from ..models.pipeline import build_full_result


@st.cache_resource(show_spinner='Running the full GWP3 model on market data…')
def get_result(force_refresh: bool = False, mode: str = 'tested'):
    """Compute and cache the complete GWP3 result (``mode``: 'tested' fixed windows | 'live' latest)."""
    return build_full_result(force_refresh=force_refresh, mode=mode)
