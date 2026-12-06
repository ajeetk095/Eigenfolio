"""Offline smoke tests: every page renders and a simulation runs end to end on synthetic prices."""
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
from src.simulation import service  # noqa: E402


def _fake_partial(tickers, start, end, force_refresh=False, chunk_size=40, progress=None):
    end_d = pd.Timestamp(end)
    idx_start = end_d - pd.Timedelta(days=1100 * 7 // 5)
    px = synthetic_prices(list(tickers), start=str(idx_start.date()), periods=1100)
    px = px.loc[(px.index >= pd.Timestamp(start)) & (px.index <= end_d)]
    return {'prices': px, 'failed': {}, 'fetched_at': '2026-01-01 00:00', 'source': 'synthetic'}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(loader, 'fetch_price_history_partial', _fake_partial)
    monkeypatch.setattr(service, 'fetch_price_history_partial', _fake_partial)

    def no_provider(*a, **k):                      # keep research pages offline and fast
        raise loader.DataFetchError('offline test')
    monkeypatch.setattr(loader, 'fetch_price_history', no_provider)

    def fake_quotes(tickers, force_refresh=False, ttl=0):
        t = list(tickers)
        return {'quotes': pd.DataFrame({'Ticker': t, 'Last Price': 100.0, 'Prev Close': 99.0,
                                        'Change %': [(-1.0) ** i for i in range(len(t))]}),
                'failed_tickers': [], 'fetched_at': 'now', 'source': 'synthetic'}
    monkeypatch.setattr(loader, 'fetch_latest_quotes', fake_quotes)


def test_live_simulation_runs_end_to_end():
    at = AppTest.from_file(str(ROOT / 'views' / 'live_simulation.py'), default_timeout=120).run()
    assert not at.exception, at.exception
    next(b for b in at.button if b.key == 'sim_run').click()
    at.run()
    assert not at.exception, at.exception
    assert at.session_state['sim_result']['result'].metrics['Total return'] is not None


def test_live_simulation_both_markets_and_strategy_switch():
    at = AppTest.from_file(str(ROOT / 'views' / 'live_simulation.py'), default_timeout=120).run()
    at.multiselect(key='sim_venues').set_value(['NASDAQ', 'NSE']).run()
    at.selectbox(key='sim_strategy').set_value('cluster_rp').run()
    assert not at.exception, at.exception
    next(b for b in at.button if b.key == 'sim_run').click()
    at.run()
    assert not at.exception, at.exception
    assert len(at.session_state['sim_result']['result'].config.symbols) == 200


@pytest.mark.parametrize('page', ['about', 'legal', 'settings', 'methodology'])
def test_static_pages_render(page):
    at = AppTest.from_file(str(ROOT / 'views' / f'{page}.py'), default_timeout=60).run()
    assert not at.exception, at.exception


def test_full_app_home_renders_without_data(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError('offline')
    monkeypatch.setattr('src.ui.cache.get_result', boom)
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=60).run()
    assert not at.exception, at.exception
    assert any('Eigenfolio' in m.value for m in at.markdown)


def test_full_app_navigates_to_live_simulation():
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=60)
    at.query_params['page'] = 'live-simulation'
    at.run()
    assert not at.exception, at.exception


@pytest.mark.parametrize('strategy', ['equal_weight', 'inverse_vol', 'min_variance', 'max_sharpe',
                                      'cluster_rp', 'momentum'])
def test_every_strategy_runs_for_india_via_ui(strategy):
    at = AppTest.from_file(str(ROOT / 'views' / 'live_simulation.py'), default_timeout=120).run()
    at.multiselect(key='sim_venues').set_value(['NSE']).run()
    at.selectbox(key='sim_range').set_value('2 years').run()
    at.selectbox(key='sim_strategy').set_value(strategy).run()
    at.selectbox(key='sim_rebalance').set_value('Weekly').run()
    assert not at.exception, at.exception
    next(b for b in at.button if b.key == 'sim_run').click()
    at.run()
    assert not at.exception, at.exception
    res = at.session_state['sim_result']['result']
    assert res.config.venues == ('NSE',) and all(s.endswith('.NS') for s in res.config.symbols)


def test_infeasible_cap_blocks_run():
    at = AppTest.from_file(str(ROOT / 'views' / 'live_simulation.py'), default_timeout=120).run()
    at.number_input(key='sim_topn').set_value(10).run()
    at.slider(key='sim_maxw').set_value(5).run()      # 10 stocks x 5% < 100%
    run_btn = next(b for b in at.button if b.key == 'sim_run')
    assert run_btn.disabled
    assert any('cap needs' in e.value for e in at.error)


def test_changed_controls_show_stale_banner():
    at = AppTest.from_file(str(ROOT / 'views' / 'live_simulation.py'), default_timeout=120).run()
    next(b for b in at.button if b.key == 'sim_run').click()
    at.run()
    at.slider(key='sim_cost').set_value(50).run()
    assert any('controls have changed' in i.value for i in at.info)


def test_header_search_opens_stock_spotlight():
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=120).run()
    sb = at.selectbox(key='ef_search')
    label = next(o for o in sb.options if o.startswith('Stock · AAPL'))
    sb.set_value(label).run()
    assert not at.exception, at.exception
    assert at.session_state['focus_symbol'] == 'AAPL'
    assert any('Stock spotlight' in m.value for m in at.markdown)


def test_header_search_opens_page():
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=120).run()
    sb = at.selectbox(key='ef_search')
    sb.set_value('Page · Settings').run()
    at.run()                      # AppTest needs one more run to follow st.switch_page
    assert not at.exception, at.exception
    assert any('<h1 class="ef-page-title">Settings</h1>' in m.value for m in at.markdown)
