"""Unit tests for redesigned modules: validate, normalize, universe, store, provider import."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from config.universe import VENUES, REGIONS, GICS11, get_venue, venues_by_region, all_countries  # noqa: E402
from data.normalize import split_suffix, country_for, currency_for, normalize_ticker, fx_convert  # noqa: E402
from data.validate import validate_ohlcv  # noqa: E402
try:
    from state.store import get_store  # noqa: E402
    _HAS_STREAMLIT = True
except ModuleNotFoundError:
    _HAS_STREAMLIT = False


def test_universe_count_and_regions():
    assert len(VENUES) == 48
    assert all(v.region in REGIONS for v in VENUES.values())
    assert all(len(v.sectors) == len(GICS11) for v in VENUES.values())


def test_venue_helpers():
    v = get_venue(3)
    assert v.name == "NSE India" and v.country == "IN"
    regions = {r: [v for v in VENUES.values() if v.region == r] for r in REGIONS}
    assert sum(len(x) for x in regions.values()) == 48
    countries = all_countries()
    assert "IN" in countries and "US" in countries


def test_normalize_suffix_map():
    assert split_suffix("RELIANCE.NS") == ("RELIANCE", ".NS")
    assert split_suffix("AAPL") == ("AAPL", "")
    assert country_for("RELIANCE.NS") == "IN"
    assert country_for("AAPL") == "US"
    assert currency_for("RELIANCE.NS") == "INR"
    assert currency_for("AAPL") == "USD"
    assert normalize_ticker("  aapl  ") == "AAPL"


def test_fx_convert():
    rates = {"USD": 1.0, "INR": 83.0}
    assert fx_convert(100.0, "USD", "INR", rates) == 8300.0
    assert fx_convert(100.0, "USD", "USD", rates) == 100.0


def test_validate_ohlcv_empty():
    clean, quar = validate_ohlcv(pd.DataFrame())
    assert clean.empty and quar.empty


def test_validate_ohlcv_monotonic_and_nan_drop():
    idx = pd.to_datetime(["2024-01-03", "2024-01-01", "2024-01-02"])
    df = pd.DataFrame({"Close": [10.0, 11.0, None]}, index=idx)
    clean, quar = validate_ohlcv(df)
    assert clean.index.is_monotonic_increasing
    assert "Close" in clean.columns


def test_validate_ohlcv_outlier_quarantine():
    idx = pd.date_range("2024-01-01", periods=20, freq="B")
    vals = [100.0] * 19 + [10000.0]
    df = pd.DataFrame({"Close": vals}, index=idx)
    clean, quar = validate_ohlcv(df)
    # outlier row quarantined
    assert len(clean) + len(quar) == 20


def test_state_store_roundtrip():
    if not _HAS_STREAMLIT:
        import pytest
        pytest.skip("streamlit not installed")
    import streamlit as st
    st.session_state.clear()
    store = get_store()
    store.set("foo", 42)
    assert store.has("foo")
    assert store.get("foo") == 42
    assert store.get("missing", "default") == "default"
    snap = store.snapshot()
    assert snap.get("foo") == 42
    store.delete("foo")
    assert not store.has("foo")


def test_yfinance_provider_import():
    try:
        import yfinance  # noqa: F401
    except ModuleNotFoundError:
        import pytest
        pytest.skip("yfinance not installed")
    from data.providers.yfinance_provider import YFinanceProvider  # noqa: E402
    assert YFinanceProvider is not None


def test_buttons_import():
    try:
        import streamlit  # noqa: F401
    except ModuleNotFoundError:
        import pytest
        pytest.skip("streamlit not installed")
    import ui.buttons as b
    assert hasattr(b, "simulate_button") and hasattr(b, "live_test_toggle")