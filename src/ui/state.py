"""Session-state helpers: notifications and recent-activity history."""
from __future__ import annotations

from datetime import datetime

import streamlit as st

MAX_ITEMS = 25


def _list(key: str) -> list:
    if key not in st.session_state:
        st.session_state[key] = []
    return st.session_state[key]


def notify(text: str, level: str = 'info') -> None:
    """Queue a message for the header notifications menu (newest first)."""
    items = _list('ef_notifications')
    items.insert(0, {'time': datetime.now().strftime('%H:%M'), 'level': level, 'text': text})
    del items[MAX_ITEMS:]


def notifications() -> list[dict]:
    return _list('ef_notifications')


def clear_notifications() -> None:
    st.session_state['ef_notifications'] = []


def log_activity(kind: str, title: str, detail: str = '') -> None:
    """Record something the user did (simulation, report view) for the home page."""
    items = _list('ef_activity')
    items.insert(0, {'kind': kind, 'title': title, 'detail': detail,
                     'time': datetime.now().strftime('%d %b %H:%M')})
    del items[MAX_ITEMS:]


def activity(kind: str | None = None) -> list[dict]:
    items = _list('ef_activity')
    return [a for a in items if kind is None or a['kind'] == kind]


def set_sim_summary(summary: dict) -> None:
    """Latest simulation headline, read by Home / Risk / Insights so they update after a run."""
    st.session_state['ef_sim_summary'] = summary


def sim_summary() -> dict | None:
    return st.session_state.get('ef_sim_summary')


def clear_sim_summary() -> None:
    st.session_state.pop('ef_sim_summary', None)
