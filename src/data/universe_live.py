"""Company universes for all 48 venues — tested (bundled) and live (Yahoo screener).

Two sources, one schema
-----------------------
* **reference** ("tested") — bundled, versioned snapshots in ``data/universes/``:
  the NASDAQ-100-like and NSE top-100 lists, curated blue-chip samples for the other
  venues (``venue_samples.csv``) and a futures catalogue (``futures.csv``). Deterministic.
* **live** — *every* equity listed on a venue, pulled at runtime from Yahoo's screener
  (no API key), paged 250 at a time, sector-tagged, cached 24 h in memory and on disk.
  When the screener fails the loader falls back to a stale cache, then to the bundled
  snapshot, and says so in :class:`VenueStatus` — it never invents companies.

Schema (all frames): venue, market, country, yahoo, symbol, name, sector, currency,
market_cap, market_cap_bn_usd, rank, asset_class, source.  ``market`` repeats ``venue`` for
backwards compatibility with the first simulation release.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from .markets import (BY_ID, EXCHANGE_COUNTRY, currency_for_symbol, venue as get_venue)
from .secrets import redact

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / 'data' / 'universes'
CACHE_DIR = ROOT / '.cache' / 'eigenfolio'
LIVE_TTL_SECONDS = 24 * 3600
PAGE = 250                      # Yahoo's maximum screener page size
MAX_ROWS_PER_EXCHANGE = 6000    # safety cap against runaway paging
COLUMNS = ['venue', 'market', 'country', 'yahoo', 'symbol', 'name', 'sector', 'currency',
           'market_cap', 'market_cap_bn_usd', 'rank', 'asset_class', 'source']

YAHOO_SECTORS = ('Technology', 'Financial Services', 'Healthcare', 'Consumer Cyclical',
                 'Consumer Defensive', 'Industrials', 'Communication Services', 'Energy',
                 'Basic Materials', 'Real Estate', 'Utilities')
_SECTOR_ALIASES = {
    'Financials': 'Financial Services', 'Health Care': 'Healthcare',
    'Consumer Discretionary': 'Consumer Cyclical', 'Consumer Staples': 'Consumer Defensive',
    'Materials': 'Basic Materials', 'Information Technology': 'Technology',
    'Telecommunication Services': 'Communication Services',
}


def normalize_sector(name) -> str:
    """Map GICS-style sector names onto Yahoo's 11 sector names (unknown → 'Unclassified')."""
    if not isinstance(name, str) or not name.strip():
        return 'Unclassified'
    name = name.strip()
    return _SECTOR_ALIASES.get(name, name)


@dataclass
class VenueStatus:
    venue: str
    source: str                  # 'live' | 'live-cache' | 'stale-cache' | 'reference' | 'none'
    rows: int = 0
    fetched_at: str = ''
    message: str = ''
    ok: bool = True
    warnings: list[str] = field(default_factory=list)


def _blank() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype=object) for c in COLUMNS})


def _finish(df: pd.DataFrame, venue_id: str, source: str, ranked: bool = True) -> pd.DataFrame:
    """Normalise to the shared schema, de-duplicate and rank within the venue."""
    df = df.copy()
    df['venue'] = venue_id
    df['market'] = venue_id
    df['yahoo'] = df['yahoo'].astype(str).str.strip()
    df = df[df['yahoo'] != ''].drop_duplicates('yahoo')
    if 'symbol' not in df or df['symbol'].isna().all():
        df['symbol'] = df['yahoo'].str.replace(r'\.[A-Z]{1,3}$', '', regex=True).str.replace('=F', '', regex=False)
    df['symbol'] = df['symbol'].fillna(df['yahoo'])
    df['name'] = df.get('name', df['symbol']).fillna(df['symbol'])
    df['sector'] = df.get('sector', pd.Series(index=df.index, dtype=object)).map(normalize_sector)
    for col in ('market_cap', 'market_cap_bn_usd'):
        df[col] = pd.to_numeric(df.get(col, np.nan), errors='coerce')
    if 'currency' not in df:
        df['currency'] = np.nan
    df['currency'] = [c if isinstance(c, str) and c else currency_for_symbol(y, get_venue(venue_id).currency)
                      for c, y in zip(df['currency'], df['yahoo'])]
    if 'country' not in df:
        df['country'] = np.nan
    df['country'] = df['country'].fillna(get_venue(venue_id).countries[0])
    if 'asset_class' not in df:
        df['asset_class'] = 'Equity'
    df['asset_class'] = df['asset_class'].fillna('Equity')
    df['source'] = source
    if ranked and df['market_cap'].notna().any():
        df = df.sort_values('market_cap', ascending=False, na_position='last', kind='stable')
    df = df.reset_index(drop=True)
    df['rank'] = np.arange(1, len(df) + 1)
    return df[COLUMNS]


# ------------------------------------------------------------ reference ---
def _read_csv(name: str) -> pd.DataFrame:
    path = DATA_DIR / name
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def reference_universe(venue_id: str) -> pd.DataFrame:
    """Bundled snapshot for one venue (empty frame when none exists)."""
    v = get_venue(venue_id)
    parts: list[pd.DataFrame] = []
    if venue_id == 'NASDAQ':
        d = _read_csv('nasdaq_top100.csv')
        if len(d):
            d = d.assign(country='United States', currency='USD',
                         market_cap=d['market_cap_bn_usd'] * 1e9)
            parts.append(d)
    elif venue_id == 'NSE':
        d = _read_csv('nse_top100.csv')
        if len(d):
            parts.append(d.assign(country='India', currency='INR', market_cap=d['market_cap_bn_usd'] * 1e9))
    samples = _read_csv('venue_samples.csv')
    if len(samples):
        s = samples[samples['venue'] == venue_id]
        if len(s):
            parts.append(s)
    if v.has_futures:
        f = _read_csv('futures.csv')
        if len(f):
            f = f[f['venue'] == venue_id].assign(asset_class='Futures', country=v.countries[0])
            parts.append(f)
    if not parts:
        return _blank()
    eq = [p for p in parts if 'asset_class' not in p]
    fut = [p for p in parts if 'asset_class' in p]
    frames = []
    if eq:
        frames.append(_finish(pd.concat(eq, ignore_index=True), venue_id, 'reference'))
    if fut:
        fu = _finish(pd.concat(fut, ignore_index=True), venue_id, 'reference', ranked=False)
        fu['rank'] = fu['rank'] + (len(frames[0]) if frames else 0)
        frames.append(fu)
    out = pd.concat(frames, ignore_index=True)
    out['rank'] = np.arange(1, len(out) + 1)
    return out[COLUMNS]


# ---------------------------------------------------------------- live ---
def _screen_all(query_fn: Callable, screen_fn: Callable, sleep: Callable[[float], None]) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        res = screen_fn(query_fn(), offset=offset, size=PAGE, sortField='intradaymarketcap', sortAsc=False)
        quotes = res.get('quotes') or []
        rows.extend(quotes)
        offset += len(quotes)
        total = int(res.get('total') or 0)
        if not quotes or offset >= total or offset >= MAX_ROWS_PER_EXCHANGE:
            break
        sleep(0.25)
    return rows


def fetch_exchange_listing(code: str, screen_fn: Callable | None = None,
                           progress: Callable[[str], None] | None = None,
                           sleep: Callable[[float], None] = time.sleep) -> pd.DataFrame:
    """All equities on one Yahoo exchange code, with sector, currency and market cap."""
    import yfinance as yf
    screen_fn = screen_fn or yf.screen
    EQ = yf.EquityQuery

    def base():
        return EQ('eq', ['exchange', code])

    rows = _screen_all(base, screen_fn, sleep)
    country = EXCHANGE_COUNTRY.get(code, '')
    data = {}
    for q in rows:
        sym = q.get('symbol')
        if not sym:
            continue
        data[sym] = {'yahoo': sym, 'name': q.get('longName') or q.get('shortName') or sym,
                     'currency': q.get('currency'), 'market_cap': q.get('marketCap'),
                     'sector': q.get('sector'), 'country': country}
    df = pd.DataFrame.from_dict(data, orient='index')
    if df.empty:
        return df
    # Sector tags: one query per sector (cheap — returns the same listing split 11 ways).
    if df['sector'].isna().all() or (df['sector'].fillna('') == '').all():
        sector_of: dict[str, str] = {}
        for sector in YAHOO_SECTORS:
            if progress:
                progress(f'{code}: sector {sector}')
            q_fn = (lambda s=sector: EQ('and', [EQ('eq', ['exchange', code]), EQ('eq', ['sector', s])]))
            try:
                for q in _screen_all(q_fn, screen_fn, sleep):
                    if q.get('symbol'):
                        sector_of[q['symbol']] = sector
            except Exception:  # noqa: BLE001 - a failed sector page leaves those companies 'Unclassified'
                continue
            sleep(0.25)
        df['sector'] = df['yahoo'].map(sector_of)
    return df.reset_index(drop=True)


def _cache_path(venue_id: str) -> Path:
    return CACHE_DIR / f'universe_{venue_id}.json'


def _cache_read(venue_id: str) -> tuple[pd.DataFrame, float] | None:
    path = _cache_path(venue_id)
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
        data = payload['data']
        df = pd.DataFrame(data['data'], columns=data['columns'])
        for col in ('market_cap', 'market_cap_bn_usd', 'rank'):
            df[col] = pd.to_numeric(df[col], errors='coerce')
        return df, float(payload['t'])
    except Exception:  # noqa: BLE001 - corrupt / missing cache is simply a miss
        return None


def _cache_write(venue_id: str, df: pd.DataFrame) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        payload = {'t': time.time(), 'data': json.loads(df.to_json(orient='split'))}
        _cache_path(venue_id).write_text(json.dumps(payload), encoding='utf-8')
    except OSError:
        pass                      # read-only filesystem: caching is an optimisation only


def clear_universe_cache(venue_ids: list[str] | None = None) -> int:
    """Delete cached live universes. Returns the number of files removed."""
    removed = 0
    for vid in venue_ids or list(BY_ID):
        try:
            _cache_path(vid).unlink()
            removed += 1
        except OSError:
            continue
    return removed


def live_universe(venue_id: str, force: bool = False, screen_fn: Callable | None = None,
                  progress: Callable[[str], None] | None = None,
                  sleep: Callable[[float], None] = time.sleep) -> tuple[pd.DataFrame, VenueStatus]:
    """Live listing for a venue with a safe fallback chain; never raises."""
    v = get_venue(venue_id)
    status = VenueStatus(venue_id, 'none')
    futures = reference_universe(venue_id)
    futures = futures[futures['asset_class'] == 'Futures'] if len(futures) else futures

    if v.coverage == 'none' or (not v.has_equities and not len(futures)):
        status.ok = False
        status.message = v.note or 'No free data source covers this venue. Use the Custom data upload.'
        return _blank(), status

    cached = _cache_read(venue_id)
    if cached and not force and time.time() - cached[1] < LIVE_TTL_SECONDS:
        status.source, status.rows = 'live-cache', len(cached[0])
        status.fetched_at = datetime.fromtimestamp(cached[1], timezone.utc).isoformat(timespec='seconds')
        return cached[0], status

    if v.has_equities:
        frames, errors = [], []
        for code in v.screener:
            if progress:
                progress(f'{v.short}: listing {code}')
            try:
                part = fetch_exchange_listing(code, screen_fn, progress, sleep)
                if len(part):
                    frames.append(part)
            except Exception as exc:  # noqa: BLE001 - provider/library errors must not crash the page
                errors.append(f'{code}: {redact(type(exc).__name__ + ": " + str(exc))[:140]}')
        if frames:
            df = _finish(pd.concat(frames, ignore_index=True), venue_id, 'live')
            if len(futures):
                fu = futures.copy()
                fu['rank'] = fu['rank'] + len(df)
                df = pd.concat([df, fu], ignore_index=True)
                df['rank'] = np.arange(1, len(df) + 1)
            _cache_write(venue_id, df)
            status.source, status.rows = 'live', len(df)
            status.fetched_at = datetime.now(timezone.utc).isoformat(timespec='seconds')
            if errors:
                status.warnings.append('Some exchanges failed and are missing: ' + '; '.join(errors))
            return df, status
        status.warnings.extend(errors or ['The screener returned no companies.'])

    # ---- fallbacks: stale cache → bundled snapshot -------------------------------
    if cached:
        status.source, status.rows, status.ok = 'stale-cache', len(cached[0]), False
        status.fetched_at = datetime.fromtimestamp(cached[1], timezone.utc).isoformat(timespec='seconds')
        status.message = 'Live listing unavailable — showing the last cached listing.'
        return cached[0], status
    ref = reference_universe(venue_id)
    if len(ref):
        status.source, status.rows, status.ok = 'reference', len(ref), False
        status.message = 'Live listing unavailable — showing the bundled snapshot.'
        return ref, status
    status.ok = False
    status.message = 'Live listing unavailable and no bundled snapshot exists for this venue.'
    return _blank(), status


def load_venues(venue_ids: list[str], mode: str = 'reference', force: bool = False,
                progress: Callable[[float, str], None] | None = None,
                screen_fn: Callable | None = None) -> tuple[pd.DataFrame, list[VenueStatus]]:
    """Universe for several venues. ``mode`` is 'reference' (bundled) or 'live'."""
    frames, statuses = [], []
    n = max(len(venue_ids), 1)
    for i, vid in enumerate(venue_ids):
        if progress:
            progress(i / n, f'Loading {get_venue(vid).short}…')
        if mode == 'live':
            df, st = live_universe(vid, force=force, screen_fn=screen_fn,
                                   progress=(lambda m, i=i: progress(i / n, m)) if progress else None)
        else:
            df = reference_universe(vid)
            st = VenueStatus(vid, 'reference' if len(df) else 'none', len(df),
                             ok=bool(len(df)),
                             message='' if len(df) else (get_venue(vid).note or 'No bundled snapshot for this venue.'))
        statuses.append(st)
        if len(df):
            frames.append(df)
    if progress:
        progress(1.0, 'Universe ready.')
    out = pd.concat(frames, ignore_index=True) if frames else _blank()
    return out, statuses


def filter_universe(df: pd.DataFrame, countries=None, sectors=None, asset_classes=None,
                    top_n_per_venue: int | None = None, search: str = '') -> pd.DataFrame:
    """Apply the UI filters. ``top_n_per_venue`` keeps the best-ranked N of each venue."""
    if not len(df):
        return df
    out = df
    if countries:
        out = out[out['country'].isin(countries)]
    if sectors:
        out = out[out['sector'].isin(sectors)]
    if asset_classes:
        out = out[out['asset_class'].isin(asset_classes)]
    if search:
        s = search.strip().lower()
        out = out[out['name'].str.lower().str.contains(s, regex=False)
                  | out['yahoo'].str.lower().str.contains(s, regex=False)]
    if top_n_per_venue:
        out = out.sort_values(['venue', 'rank']).groupby('venue', sort=False).head(int(top_n_per_venue))
    return out.reset_index(drop=True)
