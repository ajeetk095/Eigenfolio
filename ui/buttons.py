"""Shared button kit (Deliverable 9).

Semantic buttons: Refresh, Reset, Clear, Default, Sync, Live/Test toggle,
Simulate/Run, Re-run, Pause/Resume, Export, Save/Load Scenario,
Compare Runs, Celebration.
"""
from __future__ import annotations

import os

import streamlit as st

FF_BUTTON_KIT = os.getenv("FF_BUTTON_KIT", "true").lower() == "true"


def refresh_button(key: str, on_click=None, disabled: bool = False, help: str = "Re-fetch current view"):
    return st.button("Refresh", key=key, icon=":material/refresh:", disabled=disabled, help=help,
                    on_click=on_click)


def reset_button(key: str, on_click=None, disabled: bool = False, help: str = "Restore defaults for this page"):
    return st.button("Reset", key=key, icon=":material/restart_alt:", disabled=disabled, help=help,
                    on_click=on_click)


def clear_button(key: str, on_click=None, disabled: bool = False, help: str = "Clear selections + results"):
    return st.button("Clear", key=key, icon=":material/clear:", disabled=disabled, help=help,
                    on_click=on_click)


def default_button(key: str, on_click=None, disabled: bool = False, help: str = "Factory defaults"):
    return st.button("Default", key=key, icon=":material/settings_backup_restore:", disabled=disabled,
                    help=help, on_click=on_click)


def sync_button(key: str, on_click=None, disabled: bool = False, help: str = "Align all pages to current run"):
    return st.button("Sync", key=key, icon=":material/sync:", disabled=disabled, help=help, on_click=on_click)


def live_test_toggle(key: str, value: bool = False, help: str = "Toggle data mode"):
    return st.toggle("Live / Test", value=value, key=key, help=help)


def simulate_button(key: str, disabled: bool = False, help: str = "Run simulation"):
    return st.button("Simulate / Run", key=key, type="primary", icon=":material/play_arrow:",
                    disabled=disabled, help=help, width="stretch")


def rerun_button(key: str, disabled: bool = False, help: str = "Re-run with same seed"):
    return st.button("Re-run", key=key, icon=":material/replay:", disabled=disabled, help=help)


def pause_resume_button(key: str, paused: bool = False, disabled: bool = False):
    label = "Resume" if paused else "Pause"
    icon = ":material/play_arrow:" if paused else ":material/pause:"
    return st.button(label, key=key, icon=icon, disabled=disabled)


def export_button(key: str, disabled: bool = False, help: str = "Export CSV/Parquet/JSON"):
    return st.button("Export", key=key, icon=":material/download:", disabled=disabled, help=help)


def save_scenario_button(key: str, disabled: bool = False):
    return st.button("Save Scenario", key=key, icon=":material/save:", disabled=disabled)


def load_scenario_button(key: str, disabled: bool = False):
    return st.button("Load Scenario", key=key, icon=":material/folder_open:", disabled=disabled)


def compare_runs_button(key: str, disabled: bool = False):
    return st.button("Compare Runs", key=key, icon=":material/compare:", disabled=disabled)


def celebration(success: bool = True, toggleable: bool = True) -> None:
    """Fire confetti/balloons once per success, non-blocking, toggleable."""
    if not success:
        return
    if toggleable and not st.session_state.get("celebration_enabled", True):
        return
    try:
        from streamlit_extras.celebration import st_confetti  # type: ignore
        st_confetti()
    except Exception:  # noqa: BLE001
        try:
            st.balloons()
        except Exception:  # noqa: BLE001
            pass
    st.session_state["last_celebration_ts"] = __import__("datetime").datetime.utcnow().isoformat()
