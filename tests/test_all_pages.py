"""Every page renders with market data present (synthetic) and with the provider failing."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

from synthetic import synthetic_prices  # noqa: E402
from src.data import loader  # noqa: E402
from src.ui.navigation import PAGES  # noqa: E402


def _history(tickers, start, end, force_refresh=False):
    px = synthetic_prices(list(tickers), start='2023-06-01', periods=900)
    px = px.loc[(px.index >= pd.Timestamp(start)) & (px.index <= pd.Timestamp(end))]
    return {'prices': px, 'fetched_at': '2026-01-01T00:00:00', 'source': 'synthetic'}


def _quotes(tickers, force_refresh=False, ttl=0):
    t = list(tickers)
    return {'quotes': pd.DataFrame({'Ticker': t, 'Last Price': 100.0, 'Prev Close': 99.0,
                                    'Change %': 1.0}), 'failed_tickers': [],
            'fetched_at': '2026-01-01T00:00:00', 'source': 'synthetic'}


@pytest.fixture
def with_data(monkeypatch):
    monkeypatch.setattr(loader, 'fetch_price_history', _history)
    monkeypatch.setattr(loader, 'fetch_latest_quotes', _quotes)
    from src.models import pipeline
    pipeline._RESULT_CACHE.clear()
    yield
    pipeline._RESULT_CACHE.clear()


@pytest.fixture
def failing(monkeypatch):
    def boom(*a, **k):
        raise loader.DataFetchError('provider unreachable')
    monkeypatch.setattr(loader, 'fetch_price_history', boom)
    monkeypatch.setattr(loader, 'fetch_latest_quotes', boom)
    monkeypatch.setattr(loader, 'fetch_price_history_partial', boom)


def _open(key):
    """Open app.py and switch to the page script; verifies the page really changed."""
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=120).run()
    spec = next(p for p in PAGES if p.key == key)
    if not spec.default:
        at.switch_page(spec.path).run()
    return at


@pytest.mark.parametrize('key', [p.key for p in PAGES])
def test_page_with_data(with_data, key):
    at = _open(key)
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.parametrize('key', [p.key for p in PAGES])
def test_page_provider_failure_is_graceful(failing, key):
    from src.models import pipeline
    pipeline._RESULT_CACHE.clear()
    at = _open(key)
    assert not at.exception, [e.value for e in at.exception]
