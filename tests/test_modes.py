"""Data modes (tested / live / both / demo), toolbar buttons, and page rendering in every mode."""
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
from src.data import loader, universe_live  # noqa: E402
from src.models import pipeline  # noqa: E402
from src.simulation import service  # noqa: E402
from src.ui.navigation import PAGES  # noqa: E402

PAGE = str(ROOT / 'views' / 'live_simulation.py')


def _fake_partial(tickers, start, end, force_refresh=False, chunk_size=40, progress=None):
    end_d = pd.Timestamp(end)
    px = synthetic_prices(list(tickers), start=str((end_d - pd.Timedelta(days=1100 * 7 // 5)).date()), periods=1100)
    px = px.loc[(px.index >= pd.Timestamp(start)) & (px.index <= end_d)]
    return {'prices': px, 'failed': [], 'fetched_at': '2026-01-01 00:00', 'source': 'synthetic'}


def _history(tickers, start, end, force_refresh=False):
    px = synthetic_prices(list(tickers), start='2023-06-01', periods=900)
    px = px.loc[(px.index >= pd.Timestamp(start)) & (px.index <= pd.Timestamp(end))]
    return {'prices': px, 'fetched_at': '2026-01-01T00:00:00', 'source': 'synthetic'}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(loader, 'fetch_price_history_partial', _fake_partial)
    monkeypatch.setattr(service, 'fetch_price_history_partial', _fake_partial)
    monkeypatch.setattr(loader, 'fetch_price_history', _history)

    def quotes(tickers, force_refresh=False, ttl=0):
        t = list(tickers)
        return {'quotes': pd.DataFrame({'Ticker': t, 'Last Price': 100.0, 'Prev Close': 99.0, 'Change %': 1.0}),
                'failed_tickers': [], 'fetched_at': 'now', 'source': 'synthetic'}
    monkeypatch.setattr(loader, 'fetch_latest_quotes', quotes)
    monkeypatch.setattr('src.ui.simulation_view.fetch_latest_quotes', quotes)
    pipeline._RESULT_CACHE.clear()
    yield
    pipeline._RESULT_CACHE.clear()


def _run_sim(at):
    next(b for b in at.button if b.key == 'sim_run').click()
    return at.run()


def test_default_mode_is_tested_and_runs_on_reference_window():
    at = AppTest.from_file(PAGE, default_timeout=120).run()
    assert not at.exception, at.exception
    _run_sim(at)
    assert not at.exception, at.exception
    res = at.session_state['sim_result']['result']
    assert str(res.config.end) == '2025-07-31' and res.config.data_mode == 'reference'


def test_live_mode_uses_today_and_loader_fallback(monkeypatch):
    def fake_live(vid, force=False, screen_fn=None, progress=None, **kw):
        df = universe_live.reference_universe(vid)
        return df, universe_live.VenueStatus(vid, 'reference', len(df), ok=False, message='offline test')
    monkeypatch.setattr(universe_live, 'live_universe', fake_live)
    at = AppTest.from_file(PAGE, default_timeout=120)
    at.session_state['ef_mode'] = 'live'
    at.run()
    next(b for b in at.button if b.key == 'sim_load').click()
    at.run()
    assert not at.exception, at.exception
    _run_sim(at)
    assert not at.exception, at.exception
    res = at.session_state['sim_result']['result']
    assert res.config.end >= pd.Timestamp.today().date() - pd.Timedelta(days=1) and res.config.data_mode == 'live'


def test_both_mode_compares_two_windows():
    at = AppTest.from_file(PAGE, default_timeout=180)
    at.session_state['ef_mode'] = 'both'
    at.run()
    at.number_input(key='sim_topn').set_value(15).run()
    at.slider(key='sim_maxw').set_value(20).run()
    _run_sim(at)
    assert not at.exception, at.exception
    both = at.session_state['sim_results_both']
    assert set(both) == {'tested', 'live'}
    assert str(both['tested'].config.end) == '2025-07-31' and both['live'].config.end > both['tested'].config.end


def test_demo_multi_venue_run_labels_synthetic():
    at = AppTest.from_file(PAGE, default_timeout=180).run()
    at.radio(key='sim_source').set_value('demo').run()
    at.multiselect(key='sim_venues').set_value(['NASDAQ', 'LSEG', 'JPX', 'NSE']).run()
    at.number_input(key='sim_topn').set_value(8).run()
    at.slider(key='sim_maxw').set_value(20).run()
    _run_sim(at)
    assert not at.exception, at.exception
    res = at.session_state['sim_result']['result']
    assert res.config.data_mode == 'demo' and res.base_currency == 'USD'
    assert 'Synthetic' in res.source
    assert any('Synthetic' in w.value for w in at.warning)


def test_reset_and_clear_buttons():
    at = AppTest.from_file(PAGE, default_timeout=120).run()
    at.slider(key='sim_cost').set_value(55).run()
    _run_sim(at)
    assert 'sim_result' in at.session_state
    next(b for b in at.button if b.key == 'ef_clear_live_simulation').click()
    at.run()
    assert 'sim_result' not in at.session_state
    next(b for b in at.button if b.key == 'ef_reset_live_simulation').click()
    at.run()
    assert at.slider(key='sim_cost').value == 10
    assert not at.exception, at.exception


def test_every_toolbar_button_exists_on_live_simulation():
    at = AppTest.from_file(PAGE, default_timeout=60).run()
    keys = {b.key for b in at.button}
    for name in ('refresh', 'sync', 'reset', 'clear', 'defaults'):
        assert f'ef_{name}_live_simulation' in keys


@pytest.mark.parametrize('mode', ['tested', 'live', 'both'])
@pytest.mark.parametrize('key', ['home', 'portfolio_optimization', 'denoising_clustering', 'backtesting',
                                 'risk_analytics', 'investment_insights', 'market_dashboard'])
def test_pages_render_in_every_mode(key, mode):
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=180)
    at.session_state['ef_mode'] = mode
    at.run()
    spec = next(p for p in PAGES if p.key == key)
    if not spec.default:
        at.switch_page(spec.path).run()
    assert not at.exception, (key, mode, at.exception)
    assert not at.error, (key, mode, [e.value[:120] for e in at.error])
    assert len(at.metric) + len(at.dataframe) + len(at.tabs) > 0, (key, mode)


def test_live_pipeline_windows_are_anchored_at_latest_data():
    res = pipeline.build_full_result(mode='live')
    assert res['mode'] == 'live'
    assert len(res['test_ret']) == pipeline.LIVE_TEST_DAYS
    assert res['windows']['train'][1] < res['windows']['test'][0]


def test_pipeline_rejects_unknown_mode():
    with pytest.raises(ValueError):
        pipeline.build_full_result(mode='bogus')


def test_both_mode_degrades_when_live_fails(monkeypatch):
    real = pipeline.build_full_result

    def flaky(force_refresh=False, run_backtest=True, mode='tested'):
        if mode == 'live':
            raise loader.DataFetchError('live provider down')
        return real(force_refresh=force_refresh, run_backtest=run_backtest, mode=mode)
    monkeypatch.setattr('src.ui.cache.build_full_result', flaky)
    from src.ui.cache import get_result
    get_result.clear()
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=120)
    at.session_state['ef_mode'] = 'both'
    at.run()
    at.switch_page(next(p for p in PAGES if p.key == 'portfolio_optimization').path).run()
    assert not at.exception, at.exception
    assert any('unavailable' in w.value for w in at.warning)
    get_result.clear()


def test_quick_bar_run_button_runs_simulation():
    at = AppTest.from_file(PAGE, default_timeout=120).run()
    assert {'sim_run_top', 'sim_run_fab'} <= {b.key for b in at.button}
    next(b for b in at.button if b.key == 'sim_run_top').click()
    at.run()
    assert not at.exception, at.exception
    assert 'sim_result' in at.session_state


def test_custom_dates_set_start_and_end():
    from datetime import date
    at = AppTest.from_file(PAGE, default_timeout=120).run()
    at.selectbox(key='sim_range').set_value('Custom').run()
    assert not at.exception, at.exception
    at.date_input(key='sim_start_date').set_value(date(2024, 3, 1))
    at.date_input(key='sim_end_date').set_value(date(2025, 3, 1)).run()
    assert not at.exception, at.exception
    next(b for b in at.button if b.key == 'sim_run').click()
    at.run()
    res = at.session_state['sim_result']['result']
    assert (res.config.start, res.config.end) == (date(2024, 3, 1), date(2025, 3, 1))
    # an inverted range is reported and blocks the run
    at.date_input(key='sim_start_date').set_value(date(2025, 6, 1)).run()
    assert any('before' in w.value.lower() or 'start' in w.value.lower() for w in list(at.warning) + list(at.error))
    assert next(b for b in at.button if b.key == 'sim_run').disabled


def test_live_source_is_default_and_uses_downloader_not_demo(monkeypatch):
    seen = []
    orig = _fake_partial

    def spy(tickers, start, end, **kw):
        seen.append(tuple(tickers)[:1])
        return orig(tickers, start, end, **kw)
    monkeypatch.setattr(service, 'fetch_price_history_partial', spy)
    at = AppTest.from_file(PAGE, default_timeout=120).run()
    assert at.radio(key='sim_source').value == 'live'
    _run_sim(at)
    res = at.session_state['sim_result']['result']
    assert seen and res.source == 'synthetic' and 'demo' not in res.config.data_mode   # fake loader stands in for Yahoo
    next(b for b in at.button if b.key == 'sim_check').click()
    at.run()
    assert not at.exception, at.exception


def test_heavy_tabs_are_lazy_and_board_renders_when_called():
    """Quotes must not be fetched while the board tab is closed (performance), but the board must work."""
    calls = []

    def quotes(tickers, force_refresh=False, ttl=0):
        calls.append(len(tickers))
        t = list(tickers)
        return {'quotes': pd.DataFrame({'Ticker': t, 'Last Price': 10.0, 'Prev Close': 9.0, 'Change %': 11.1}),
                'failed_tickers': [], 'fetched_at': 'now', 'source': 'synthetic'}
    import streamlit as st  # noqa: F401
    at = AppTest.from_file(PAGE, default_timeout=60).run()
    assert not calls and not at.exception

    script = (
        "import pandas as pd\n"
        "from src.data.universe_live import load_venues\n"
        "from src.ui.simulation_view import render_venue_board\n"
        "df,_ = load_venues(['NASDAQ'], 'reference')\n"
        "def q(t, force_refresh=False, ttl=0):\n"
        "    t=list(t); return {'quotes': pd.DataFrame({'Ticker': t,'Last Price':10.0,'Prev Close':9.0,'Change %':11.1}),"
        "'failed_tickers': [], 'source': 'synthetic'}\n"
        "render_venue_board(df.head(5), False, 60, quote_fn=q)\n")
    at2 = AppTest.from_string(script, default_timeout=60).run()
    assert not at2.exception, at2.exception
    assert any('Quotes loaded' in m.label for m in at2.metric)
