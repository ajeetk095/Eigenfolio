"""Multi-venue / multi-currency simulation with synthetic data (no network)."""
from datetime import date

import pandas as pd
import pytest

from src.data import markets
from src.data.demo import fetch_demo_history
from src.data.loader import DataFetchError
from src.simulation.models import SimulationConfig, SimulationError
from src.simulation.service import run_simulation

SYMS = ['AAPL', 'MSFT', 'SHEL.L', '7203.T', 'SAP.DE', 'RELIANCE.NS']
META = pd.DataFrame({'yahoo': SYMS, 'name': SYMS, 'sector': ['Technology'] * 6,
                     'currency': ['USD', 'USD', 'GBp', 'JPY', 'EUR', 'INR']})


def _cfg(**kw):
    base = dict(country='US', symbols=tuple(SYMS), start=date(2024, 1, 2), end=date(2024, 12, 31),
                strategy='equal_weight', max_weight=0.5, mc_enabled=False, benchmark='NONE', base_currency='USD')
    base.update(kw)
    return SimulationConfig(**base)


def test_catalogue_has_48_unique_venues():
    assert len(markets.VENUES) == 48 and len({v.id for v in markets.VENUES}) == 48


def test_multicurrency_run_converts_and_reports():
    res, _ = run_simulation(_cfg(), META, fetcher=fetch_demo_history, today=date(2025, 1, 15))
    assert res.base_currency == 'USD'
    assert any('converted' in n for n in res.notes)
    assert set(res.final_weights.index) <= set(SYMS) and len(res.final_weights) >= 2


def test_base_currency_changes_result():
    a, _ = run_simulation(_cfg(base_currency='USD'), META, fetcher=fetch_demo_history, today=date(2025, 1, 15))
    b, _ = run_simulation(_cfg(base_currency='EUR'), META, fetcher=fetch_demo_history, today=date(2025, 1, 15))
    assert b.base_currency == 'EUR'
    assert a.equity.iloc[-1] != pytest.approx(b.equity.iloc[-1])


def test_symbol_cap_enforced():
    many = tuple(f'S{i}' for i in range(301))
    with pytest.raises(SimulationError):
        run_simulation(_cfg(symbols=many), META, fetcher=fetch_demo_history, today=date(2025, 1, 15))


def test_benchmark_converted_to_base():
    res, _ = run_simulation(_cfg(benchmark='^N225', benchmark_currency='JPY'), META,
                            fetcher=fetch_demo_history, today=date(2025, 1, 15))
    assert res.benchmark_equity is not None and res.benchmark_equity.notna().all()


def test_unknown_currency_symbol_is_dropped_not_guessed():
    meta = META.copy()
    meta.loc[3, 'currency'] = 'XXX'
    def no_xxx(tickers, start, end, **kw):          # a feed with no history for the unknown currency
        ok = [t for t in tickers if 'XXX' not in t]
        if not ok:
            raise DataFetchError('no data')
        out = fetch_demo_history(ok, start, end)
        out['failed'] = [t for t in tickers if 'XXX' in t]
        return out
    res, _ = run_simulation(_cfg(), meta, fetcher=no_xxx, today=date(2025, 1, 15))
    assert '7203.T' in res.dropped


def test_gap_filler_used_and_noted():
    def missing_aapl(tickers, start, end, **kw):
        ok = [t for t in tickers if t != 'AAPL']
        out = fetch_demo_history(ok, start, end)
        out['failed'] = [t for t in tickers if t == 'AAPL']
        return out

    def filler(symbols, start, end):
        return fetch_demo_history(symbols, start, end)['prices'], {s: 'Polygon' for s in symbols}
    res, _ = run_simulation(_cfg(), META, fetcher=missing_aapl, gap_filler=filler, today=date(2025, 1, 15))
    assert any('Polygon' in n for n in res.notes) and any('converted' in n for n in res.notes)
    assert 'AAPL' not in res.dropped


def test_custom_prices_and_csv_parser():
    import numpy as np
    from src.data.custom import CustomDataError, parse_price_csv
    idx = pd.bdate_range('2022-01-03', periods=600)
    df = pd.DataFrame({'Date': idx, 'AAA': np.linspace(10, 20, 600), 'BBB': np.linspace(30, 25, 600),
                       'BAD': -1.0})
    prices, notes = parse_price_csv(df.to_csv(index=False).encode())
    assert list(prices.columns) == ['AAA', 'BBB'] and any('BAD' in n for n in notes)
    for bad in (b'', b'a,b\n1,2\n'):
        with pytest.raises(CustomDataError):
            parse_price_csv(bad)
    meta = pd.DataFrame({'yahoo': ['AAA', 'BBB'], 'name': ['A', 'B'], 'sector': ['Custom'] * 2})
    cfg = SimulationConfig(country='US', symbols=('AAA', 'BBB'), start=date(2023, 9, 1), end=date(2024, 6, 28),
                           strategy='equal_weight', max_weight=0.5, mc_enabled=False, benchmark='NONE',
                           base_currency='AED', data_mode='custom')
    res, _ = run_simulation(cfg, meta, prices_override=prices, today=date(2024, 7, 1))
    assert res.base_currency == 'AED' and res.metrics['Final value'] > 0
