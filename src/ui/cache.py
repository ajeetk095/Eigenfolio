"""Cached accessors shared by pages (model result, price history, live quotes)."""
from __future__ import annotations

import streamlit as st

from ..models.pipeline import build_full_result


@st.cache_resource(ttl=7200, show_spinner='Running the full GWP3 model on market data…')
def get_result(force_refresh: bool = False, mode: str = 'tested'):
    """Compute and cache the complete GWP3 result (``mode``: 'tested' fixed windows | 'live' latest)."""
    return build_full_result(force_refresh=force_refresh, mode=mode)


_SYNC_COOLDOWN_S = 120
_LAST_SYNC = {'t': 0.0}


def sync_models() -> bool:
    """Clear the shared model cache at most once per cooldown.

    The cache is process-wide, so an unthrottled Sync from one visitor would force every other
    visitor to recompute. Returns True when the cache was actually cleared.
    """
    import time
    now = time.monotonic()
    if now - _LAST_SYNC['t'] < _SYNC_COOLDOWN_S:
        return False
    _LAST_SYNC['t'] = now
    get_result.clear()
    return True
