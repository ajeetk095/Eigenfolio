"""Redesigned Live Simulation page (Deliverable 8).

Feature-flagged (FF_NEW_UNIVERSE). Falls back to legacy views/live_simulation.py
when the flag is off. Additive: nothing removed.
"""
from __future__ import annotations

import os

import streamlit as st

FF_NEW_UNIVERSE = os.getenv("FF_NEW_UNIVERSE", "false").lower() == "true"

if not FF_NEW_UNIVERSE:
    # Fallback to legacy page
    from views.live_simulation import *  # noqa: F401,F403
else:
    from config.universe import VENUES, all_countries, all_regions, get_venue
    from data.cache import snapshot_hash
    from state.store import get_store

    st.set_page_config(page_title="Live Simulation (v2)", layout="wide")
    st.title("Live Simulation — Redesigned")
    st.caption("TEST DATA mode by default. Toggle Live in the sidebar.")

    store = get_store()
    data_mode = store.get("data_mode", "test")
    st.sidebar.toggle("Live data mode", value=(data_mode == "live"), key="live_toggle")
    store.set("data_mode", "live" if st.session_state.get("live_toggle") else "test")

    # Cascading selectors
    region = st.selectbox("Region", all_regions(), key="ls_region")
    countries = sorted({v.country for v in VENUES.values() if v.region == region})
    country = st.selectbox("Country", ["All"] + countries, key="ls_country")
    venues = [v for v in VENUES.values() if v.region == region and (country == "All" or v.country == country)]
    venue = st.selectbox("Market / Venue", [v.name for v in venues], key="ls_venue")
    st.write(f"Selected venue: {venue} — {len(venues)} venues in scope")

    # Sector (GICS-11)
    v = next(x for x in venues if x.name == venue)
    sector = st.selectbox("Sector", ["All"] + list(v.sectors), key="ls_sector")
    st.caption(f"Sectors: {len(v.sectors)} (GICS-11)")

    # Time range presets
    preset = st.selectbox("Time range", ["1D","5D","1M","3M","6M","YTD","1Y","3Y","5Y","10Y","MAX","Custom"],
                          key="ls_range")

    # Buttons
    c1, c2, c3, c4 = st.columns(4)
    if c1.button("Simulate / Run", key="ls_run"):
        st.session_state["sim_result"] = {"venue": venue, "sector": sector, "range": preset, "ts": __import__("datetime").datetime.utcnow().isoformat()}
        store.set("simulation_results", st.session_state["sim_result"])
        store.set("last_run_ts", st.session_state["sim_result"]["ts"])
        st.success("Simulation complete (test data).")
        st.balloons()
    if c2.button("Reset", key="ls_reset"):
        for k in ("ls_region","ls_country","ls_sector","ls_range"):
            st.session_state.pop(k, None)
        st.rerun()
    if c3.button("Clear", key="ls_clear"):
        st.session_state.pop("sim_result", None)
        store.set("simulation_results", None)
        st.rerun()
    if c4.button("Sync", key="ls_sync"):
        store.set("last_run_ts", __import__("datetime").datetime.utcnow().isoformat())
        st.toast("State synced.")

    st.info(f"Data mode: {store.get('data_mode','test').upper()} — provenance badge: source=synthetic, ttl=n/a")
    if st.session_state.get("sim_result"):
        st.json(st.session_state["sim_result"])
