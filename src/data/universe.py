"""
Market universes for the live simulation: NASDAQ top 100 and NSE (India) top 100.

The constituent lists live in ``data/universes/*.csv`` (plain data, easy to review
and update) with provenance in ``data/universes/meta.json``. Nothing here talks to
the network: the app validates every symbol against the market-data provider at
run time and reports (never hides) symbols that cannot be downloaded.

Refresh the lists with ``scripts/update_universes.py``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, time
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

UNIVERSE_DIR = Path(__file__).resolve().parents[2] / 'data' / 'universes'
UNIVERSE_COLUMNS = ['rank', 'symbol', 'yahoo', 'name', 'sector', 'market_cap_bn_usd']


@dataclass(frozen=True)
class Market:
    """Static description of a supported market."""
    key: str                 # 'US' | 'IN'
    label: str               # shown in the UI
    exchange: str
    universe_name: str
    currency: str
    currency_symbol: str
    timezone: str
    opens: time
    closes: time
    default_rf: float        # editable assumption, annual
    default_benchmark: str   # key into BENCHMARKS
    flag: str


MARKETS: dict[str, Market] = {
    'US': Market('US', 'United States', 'NASDAQ', 'NASDAQ Top 100', 'USD', '$',
                 'America/New_York', time(9, 30), time(16, 0), 0.040, 'NDX', '🇺🇸'),
    'IN': Market('IN', 'India', 'NSE', 'NSE Top 100 (NIFTY 100)', 'INR', '₹',
                 'Asia/Kolkata', time(9, 15), time(15, 30), 0.065, 'NIFTY50', '🇮🇳'),
}

# Benchmarks: key -> (label, Yahoo symbol, fallback symbol or None)
BENCHMARKS: dict[str, tuple[str, str, str | None]] = {
    'NDX': ('Nasdaq-100 (^NDX)', '^NDX', None),
    'NIFTY50': ('NIFTY 50 (^NSEI)', '^NSEI', None),
    'NIFTY100': ('NIFTY 100 (^CNX100)', '^CNX100', '^NSEI'),
    'SPX': ('S&P 500 (^GSPC)', '^GSPC', None),
    # Total-return proxies (ETF adjusted closes include dividends, like the stocks)
    'QQQ': ('Nasdaq-100 total return (QQQ ETF)', 'QQQ', None),
    'SPY': ('S&P 500 total return (SPY ETF)', 'SPY', None),
    'NIFTYBEES': ('NIFTY 50 total return (NIFTYBEES ETF)', 'NIFTYBEES.NS', None),
    'NONE': ('No benchmark', '', None),
}

BOTH = 'BOTH'
COUNTRY_OPTIONS = ['US', 'IN', BOTH]


def country_label(key: str) -> str:
    if key == BOTH:
        return '🌐 Both markets (NASDAQ + NSE)'
    m = MARKETS[key]
    return f'{m.flag} {m.label} — {m.universe_name}'


@lru_cache(maxsize=1)
def universe_meta() -> dict:
    path = UNIVERSE_DIR / 'meta.json'
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))


@lru_cache(maxsize=4)
def load_universe(market_key: str) -> pd.DataFrame:
    """Return the ordered universe for one market as a DataFrame.

    Columns: rank, symbol, yahoo, name, sector, market (key), currency.
    Raises ``ValueError`` for an unknown market and ``FileNotFoundError`` when the
    data file is missing from the deployment.
    """
    if market_key not in MARKETS:
        raise ValueError(f'Unknown market: {market_key!r}')
    meta = universe_meta().get(market_key, {})
    path = UNIVERSE_DIR / meta.get('file', '')
    df = pd.read_csv(path, dtype={'symbol': str, 'yahoo': str})
    missing = {'rank', 'symbol', 'yahoo', 'name', 'sector'} - set(df.columns)
    if missing:
        raise ValueError(f'{path.name} is missing columns: {sorted(missing)}')
    df = df.drop_duplicates('yahoo').sort_values('rank').reset_index(drop=True)
    df['market'] = market_key
    df['currency'] = MARKETS[market_key].currency
    return df


def load_universes(country: str) -> pd.DataFrame:
    """Universe for one market or both combined (US first, then India)."""
    keys = list(MARKETS) if country == BOTH else [country]
    frames = [load_universe(k) for k in keys]
    out = pd.concat(frames, ignore_index=True)
    return out.drop_duplicates('yahoo').reset_index(drop=True)


def select_top_n(universe: pd.DataFrame, top_n: int) -> pd.DataFrame:
    """Top ``top_n`` names *per market* by list rank (approximate market cap)."""
    return (universe.sort_values(['market', 'rank'])
            .groupby('market', group_keys=False).head(int(top_n))
            .sort_values(['market', 'rank']).reset_index(drop=True))


def benchmark_for(country: str) -> str:
    return 'NDX' if country == BOTH else MARKETS[country].default_benchmark


def default_rf(country: str) -> float:
    if country == BOTH:
        return round(sum(m.default_rf for m in MARKETS.values()) / len(MARKETS), 4)
    return MARKETS[country].default_rf


def market_status(market_key: str, now_utc: datetime | None = None) -> dict:
    """Approximate open/closed state from the regular trading session.

    Exchange holidays and early closes are *not* modelled, so the result is
    labelled approximate wherever it is shown.
    """
    m = MARKETS[market_key]
    now = (now_utc or datetime.now(ZoneInfo('UTC'))).astimezone(ZoneInfo(m.timezone))
    is_weekday = now.weekday() < 5
    is_open = is_weekday and m.opens <= now.time() < m.closes
    return {
        'market': market_key,
        'exchange': m.exchange,
        'open': bool(is_open),
        'label': 'Open' if is_open else ('Closed (weekend)' if not is_weekday else 'Closed'),
        'local_time': now.strftime('%a %H:%M'),
        'timezone': m.timezone,
    }
