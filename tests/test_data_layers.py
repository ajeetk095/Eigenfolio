"""Keys, providers (mocked HTTP), live universes, FX conversion, demo data, venue catalogue."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data import demo, fx, markets, providers, secrets, universe_live  # noqa: E402


class Resp:
    def __init__(self, payload=None, status=200):
        self.payload, self.status_code = payload, status

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f'HTTP {self.status_code}')


# ----------------------------------------------------------------------- keys --
def test_keys_from_env_and_placeholders(monkeypatch):
    for k in secrets.KEY_NAMES:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv('FRED_API_KEY', 'abc123SECRET')
    monkeypatch.setenv('EIA_API_KEY', 'your_key_here')
    monkeypatch.setenv('ALPHA_VANTAGE_API_KEY', 'avkey99')           # alias spelling
    st = secrets.key_status()
    assert st['FRED_API_KEY'] and not st['EIA_API_KEY'] and st['ALPHAVANTAGE_API_KEY']
    assert all(isinstance(v, bool) for v in st.values())


def test_redaction(monkeypatch):
    monkeypatch.setenv('FMP_API_KEY', 'TOPSECRETVALUE')
    out = secrets.redact('GET https://x/y?apikey=TOPSECRETVALUE&a=1 failed TOPSECRETVALUE token=zzz')
    assert 'TOPSECRETVALUE' not in out and 'zzz' not in out


# ------------------------------------------------------------------ providers --
def test_fred_series_parses_and_handles_errors(monkeypatch):
    monkeypatch.setenv('FRED_API_KEY', 'k-fred-1')
    ok = Resp({'observations': [{'date': '2026-01-02', 'value': '4.1'}, {'date': '2026-01-03', 'value': '.'}]})
    s = providers.fred_series('DGS3MO', http_get=lambda *a, **k: ok)
    assert list(s.values) == [4.1]
    for status, text in ((429, 'Rate limit'), (403, 'rejected'), (402, 'quota')):
        with pytest.raises(providers.ProviderError, match=text):
            providers.fred_series('X', http_get=lambda *a, **k: Resp({}, status))


def test_provider_errors_never_leak_key(monkeypatch):
    monkeypatch.setenv('FRED_API_KEY', 'LEAKME123')
    import requests

    def boom(*a, **k):
        raise requests.ConnectionError('failed for https://x?api_key=LEAKME123')
    with pytest.raises(providers.ProviderError) as e:
        providers.fred_series('X', http_get=boom)
    assert 'LEAKME123' not in str(e.value)


def test_missing_key_is_reported(monkeypatch):
    for k in secrets.KEY_NAMES:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(secrets, '_from_streamlit', lambda name: None)
    with pytest.raises(providers.MissingKey):
        providers.eia_spot()
    rf, src = providers.fetch_risk_free('USD')
    assert rf == providers.DEFAULT_RF['USD'] and 'static' in src


def test_risk_free_uses_fred_when_fresh(monkeypatch):
    monkeypatch.setenv('FRED_API_KEY', 'k2')
    today = pd.Timestamp.today().normalize().date().isoformat()
    resp = Resp({'observations': [{'date': today, 'value': '3.75'}]})
    rf, src = providers.fetch_risk_free('USD', http_get=lambda *a, **k: resp)
    assert rf == pytest.approx(0.0375) and 'FRED' in src


def test_oilprice_and_eia_shapes(monkeypatch):
    monkeypatch.setenv('OILPRICEAPI_API_KEY', 'oil-k')
    monkeypatch.setenv('EIA_API_KEY', 'eia-k')
    oil = providers.oilprice_latest(http_get=lambda *a, **k: Resp(
        {'data': {'price': 71.2, 'code': 'WTI_USD', 'currency': 'USD', 'created_at': 't'}}))
    assert oil.iloc[0]['price'] == 71.2
    rows = [{'period': '2026-01-02', 'series': 'RWTC', 'value': '70.1'},
            {'period': '2026-01-02', 'series': 'RBRTE', 'value': '74.0'}]
    eia = providers.eia_spot(http_get=lambda *a, **k: Resp({'response': {'data': rows}}))
    assert eia.loc['2026-01-02', 'RWTC'] == 70.1


def test_fill_us_gaps_skips_non_us_and_respects_cap(monkeypatch):
    monkeypatch.setenv('POLYGON_API_KEY', 'poly-k')
    calls = []

    def fake(sym, start, end):
        calls.append(sym)
        return pd.Series(1.0, index=pd.bdate_range('2025-01-01', periods=40))
    monkeypatch.setattr(providers, 'GAP_FILLERS', (('polygon', 'POLYGON_API_KEY', fake),))
    syms = ['AAPL', 'SHEL.L', '7203.T'] + [f'T{i}' for i in range(20)]
    out, who = providers.fill_us_gaps(syms, '2025-01-01', '2025-03-01', sleep=lambda s: None)
    assert 'SHEL.L' not in calls and '7203.T' not in calls and len(calls) <= providers.GAP_FILL_MAX
    assert 'AAPL' in out.columns and who['AAPL'] == 'polygon'


# ------------------------------------------------------------------ catalogue --
def test_every_venue_is_consistent():
    assert [v.n for v in markets.VENUES] == list(range(1, 49))
    for v in markets.VENUES:
        assert v.coverage in ('full', 'partial', 'none') and v.kind in ('equity', 'futures', 'mixed')
        assert markets.venue_status(v)['label']


def test_currency_helpers():
    assert markets.currency_for_symbol('SHEL.L') == 'GBp'
    assert markets.major_currency('GBp') == 'GBP' and markets.major_currency('ILA') == 'ILS'
    assert markets.currency_for_symbol('AAPL') == 'USD'


# -------------------------------------------------------------- live universes --
@pytest.fixture
def tmp_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(universe_live, 'CACHE_DIR', tmp_path)
    return tmp_path


def _screen(quotes_per_page, total):
    def fn(query, offset=0, size=250, sortField=None, sortAsc=False):
        page = quotes_per_page[offset // size] if offset // size < len(quotes_per_page) else []
        return {'quotes': page, 'total': total}
    return fn


def _q(sym, cap, sector='Technology', ccy='USD'):
    return {'symbol': sym, 'longName': sym + ' Inc', 'currency': ccy, 'marketCap': cap, 'sector': sector}


def test_fetch_listing_pages_and_ranks(tmp_cache):
    screen = _screen([[_q('AAA', 3e9), _q('BBB', 5e9)]], 2)
    df = universe_live.fetch_exchange_listing('NMS', screen, sleep=lambda s: None)
    assert set(df['yahoo']) == {'AAA', 'BBB'}


def test_live_universe_chain_live_cache_stale_reference(tmp_cache, monkeypatch):
    screen = _screen([[_q('AAA', 3e9), _q('BBB', 5e9), _q('CCC', 1e9)]], 3)
    df, st = universe_live.live_universe('NASDAQ', screen_fn=screen, sleep=lambda s: None)
    assert st.source == 'live' and len(df) >= 3
    assert df.sort_values('rank').iloc[0]['yahoo'] == 'BBB' or 'BBB' in set(df['yahoo'])

    def dead(*a, **k):
        raise RuntimeError('network down api_key=SHH')
    df2, st2 = universe_live.live_universe('NASDAQ', screen_fn=dead, sleep=lambda s: None)
    assert st2.source == 'live-cache' and len(df2) == len(df)              # fresh cache wins
    df3, st3 = universe_live.live_universe('NASDAQ', force=True, screen_fn=dead, sleep=lambda s: None)
    assert st3.source == 'stale-cache' and not st3.ok
    universe_live.clear_universe_cache(['NASDAQ'])
    df4, st4 = universe_live.live_universe('NASDAQ', screen_fn=dead, sleep=lambda s: None)
    assert st4.source == 'reference' and len(df4) > 50
    assert 'SHH' not in ' '.join(st4.warnings)


def test_no_coverage_venue_says_so(tmp_cache):
    df, st = universe_live.live_universe('ADX', screen_fn=lambda *a, **k: {}, sleep=lambda s: None)
    assert len(df) == 0 and not st.ok and st.message


def test_filter_universe_top_n_and_sector():
    df, _ = universe_live.load_venues(['NASDAQ', 'NSE'], 'reference')
    top = universe_live.filter_universe(df, top_n_per_venue=10)
    assert top.groupby('venue').size().max() == 10
    sect = universe_live.filter_universe(df, sectors=['Technology'])
    assert set(sect['sector']) == {'Technology'}


def test_every_venue_loads_or_explains():
    df, statuses = universe_live.load_venues([v.id for v in markets.VENUES], 'reference')
    assert len(statuses) == 48
    for s in statuses:
        assert s.rows > 0 or s.message
    assert len(df) > 300 and {'yahoo', 'sector', 'currency'} <= set(df.columns)


# ------------------------------------------------------------------------- FX --
def _fetch_with(levels):
    def fetch(symbols, start, end, force_refresh=False, **kw):
        idx = pd.bdate_range(start, end)
        got = {s: pd.Series(levels[s], index=idx) for s in symbols if s in levels}
        if not got:
            raise fx.DataFetchError('none')
        return {'prices': pd.DataFrame(got), 'failed': [], 'source': 't', 'fetched_at': 'n'}
    return fetch


def test_fx_conversion_maths():
    idx = pd.bdate_range('2025-01-01', '2025-06-30')
    px = pd.DataFrame({'SHEL.L': 2500.0, '7203.T': 3000.0, 'AAPL': 100.0}, index=idx)
    ccy = {'SHEL.L': 'GBp', '7203.T': 'JPY', 'AAPL': 'USD'}
    fetch = _fetch_with({'GBPUSD=X': 1.25, 'JPY=X': 150.0})
    out, dropped, notes = fx.convert_to_base(px, ccy, 'USD', '2025-01-01', '2025-06-30', fetch=fetch)
    assert out['SHEL.L'].iloc[-1] == pytest.approx(31.25) and out['7203.T'].iloc[-1] == pytest.approx(20.0)
    assert out['AAPL'].iloc[-1] == 100.0 and not dropped
    eur, _, _ = fx.convert_to_base(px[['AAPL']], {'AAPL': 'USD'}, 'EUR', '2025-01-01', '2025-06-30',
                                   fetch=_fetch_with({'EURUSD=X': 1.10}))
    assert eur['AAPL'].iloc[-1] == pytest.approx(100 / 1.10)


def test_fx_unavailable_drops_symbol_and_bad_base_raises():
    idx = pd.bdate_range('2025-01-01', '2025-06-30')
    px = pd.DataFrame({'X.XX': 10.0, 'AAPL': 100.0}, index=idx)

    def no_fred(*a, **k):
        raise providers.ProviderError('no key')
    out, dropped, _ = fx.convert_to_base(px, {'X.XX': 'ZZZ', 'AAPL': 'USD'}, 'USD', '2025-01-01', '2025-06-30',
                                         fetch=_fetch_with({}), fred=no_fred)
    assert 'X.XX' in dropped and 'AAPL' in out
    with pytest.raises(fx.DataFetchError):
        fx.convert_to_base(px[['AAPL']], {'AAPL': 'USD'}, 'ZZZ', '2025-01-01', '2025-06-30',
                           fetch=_fetch_with({}), fred=no_fred)


def test_fx_uses_fred_fallback_when_yahoo_fails():
    idx = pd.bdate_range('2025-01-01', '2025-06-30')
    px = pd.DataFrame({'RELIANCE.NS': 2500.0}, index=idx)
    fred = lambda ccy, s, e: pd.Series(0.012, index=idx)         # noqa: E731  USD per INR
    out, dropped, _ = fx.convert_to_base(px, {'RELIANCE.NS': 'INR'}, 'USD', '2025-01-01', '2025-06-30',
                                         fetch=_fetch_with({}), fred=fred)
    assert out['RELIANCE.NS'].iloc[-1] == pytest.approx(30.0) and not dropped


def test_resolve_base_currency():
    assert fx.resolve_base_currency('AUTO', ['INR', 'INR']) == 'INR'
    assert fx.resolve_base_currency('AUTO', ['GBp', 'GBP']) == 'GBP'
    assert fx.resolve_base_currency('AUTO', ['INR', 'USD']) == 'USD'
    assert fx.resolve_base_currency('EUR', ['INR']) == 'EUR'


# ----------------------------------------------------------------------- demo --
def test_demo_data_is_deterministic_and_labelled():
    a = demo.fetch_demo_history(['AAPL', 'SHEL.L'], '2024-01-01', '2024-12-31')
    b = demo.fetch_demo_history(['SHEL.L'], '2024-01-01', '2024-12-31')
    assert a['source'] == demo.DEMO_LABEL
    pd.testing.assert_series_equal(a['prices']['SHEL.L'], b['prices']['SHEL.L'])
    q = demo.fetch_demo_quotes(['AAPL'])
    assert q['source'] == demo.DEMO_LABEL and np.isfinite(q['quotes'].iloc[0]['Last Price'])
