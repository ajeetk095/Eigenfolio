"""Central state store backed by Streamlit session_state (Deliverable 7).

Additive: wraps ``st.session_state`` so pages share a single, typed access
point. No existing state helpers are touched.
"""
from __future__ import annotations

from typing import Any, Optional

import streamlit as st


class StateStore:
    """Thin wrapper around ``st.session_state`` with a shared namespace."""

    PREFIX = "ef_store_"

    def _key(self, key: str) -> str:
        return f"{self.PREFIX}{key}"

    def get(self, key: str, default: Any = None) -> Any:
        return st.session_state.get(self._key(key), default)

    def set(self, key: str, value: Any) -> None:
        st.session_state[self._key(key)] = value

    def delete(self, key: str) -> None:
        st.session_state.pop(self._key(key), None)

    def has(self, key: str) -> bool:
        return self._key(key) in st.session_state

    def snapshot(self) -> dict:
        return {k[len(self.PREFIX):]: v for k, v in st.session_state.items()
                if k.startswith(self.PREFIX)}


_store: Optional[StateStore] = None


def get_store() -> StateStore:
    global _store
    if _store is None:
        _store = StateStore()
    return _store