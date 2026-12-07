"""Optional keyed data providers: FRED, EIA, OilPriceAPI, Polygon, Alpha Vantage, FMP.

Honest scope (free-tier reality, checked Dec 2026 — verify against your dashboard):

* **Yahoo Finance (no key)** is the bulk source for prices, FX and company lists.
* **FRED**  — risk-free rates and FX fallback (reliable, generous limits).
* **EIA**   — daily WTI / Brent / Henry Hub spot prices for the commodity context panel.
* **OilPriceAPI** — latest oil / gas spot (free plan ≈ 50 requests per day, 60 per minute).
* **Polygon, Alpha Vantage, FMP** — *gap-fillers* for a handful of **US** symbols when Yahoo
  fails. Free tiers are tiny (Alpha Vantage ≈ 25 requests/day; FMP 250/day with no bulk
  endpoints; Polygon ≈ 5/minute), so they cannot supply whole universes.

Every function returns data or raises :class:`ProviderError` with a message that has all
keys redacted. Nothing here is called unless the matching key is configured.
"""
from __future__ import annotations

import time
from datetime import date, timedelta
from collections.abc import Callable

import pandas as pd
import requests

from .secrets import get_key, redact

TIMEOUT = 15
USER_AGENT = 'Eigenfolio/2.1 (research app)'


class ProviderError(RuntimeError):
    """A provider call failed. The message never contains an API key."""


def _one_year_ago() -> str:
    return (date.today() - timedelta(days=365)).isoformat()


class MissingKey(ProviderError):
    """The required API key is not configured."""


def _need(name: str) -> str:
    key = get_key(name)
    if not key:
        raise MissingKey(f'{name} is not configured.')
    return key


_RESP_CACHE: dict = {}          # process-wide: protects the owner's free-tier quotas from repeat clicks
_RESP_TTL_S = 3600


def _cache_key(url: str, params: dict | None) -> str:
    # the API key is deliberately excluded: it is constant per deployment and must never be stored
    safe = sorted((k, str(v)) for k, v in (params or {}).items()
                  if k.lower() not in ('api_key', 'apikey', 'key', 'token'))
    return f'{url}?{safe}'


def _get_json(url: str, key: str, params: dict | None = None, headers: dict | None = None,
              http_get: Callable = requests.get):
    """GET and decode JSON; every failure becomes a redacted :class:`ProviderError`.

    Successful responses are cached for an hour (shared across sessions) when the default
    HTTP client is used, so repeated button presses cannot burn provider quotas.
    """
    import time
    ck = _cache_key(url, params) if http_get is requests.get else None
    if ck:
        hit = _RESP_CACHE.get(ck)
        if hit and time.monotonic() - hit[0] < _RESP_TTL_S:
            return hit[1]
    data = _get_json_uncached(url, key, params, headers, http_get)
    if ck:
        if len(_RESP_CACHE) > 256:
            _RESP_CACHE.clear()
        _RESP_CACHE[ck] = (time.monotonic(), data)
    return data


def _get_json_uncached(url: str, key: str, params: dict | None, headers: dict | None,
                       http_get: Callable):
    try:
        resp = http_get(url, params=params, headers={'User-Agent': USER_AGENT, **(headers or {})},
                        timeout=TIMEOUT)
        if resp.status_code == 429:
            raise ProviderError('Rate limit reached (HTTP 429). Wait a minute or reduce requests.')
        if resp.status_code == 402:
            raise ProviderError('Daily quota exhausted for this provider (HTTP 402).')
        if resp.status_code in (401, 403):
            raise ProviderError(f'The provider rejected the API key (HTTP {resp.status_code}).')
        resp.raise_for_status()
        return resp.json()
    except ProviderError:
        raise
    except requests.RequestException as exc:
        raise ProviderError(redact(f'Request failed: {type(exc).__name__}: {exc}', key)) from None
    except ValueError:
        raise ProviderError('The provider returned a response that is not valid JSON.') from None


# --------------------------------------------------------------------- FRED ---
FRED_URL = 'https://api.stlouisfed.org/fred/series/observations'


def fred_series(series_id: str, start: str | None = None, end: str | None = None,
                http_get: Callable = requests.get) -> pd.Series:
    """Daily/monthly observations as a float Series indexed by date ('.' = missing → dropped)."""
    key = _need('FRED_API_KEY')
    params = {'series_id': series_id, 'api_key': key, 'file_type': 'json'}
    if start:
        params['observation_start'] = start
    if end:
        params['observation_end'] = end
    data = _get_json(FRED_URL, key, params, http_get=http_get)
    obs = data.get('observations')
    if obs is None:
        raise ProviderError(f'FRED returned no observations for {series_id}: {redact(data.get("error_message", ""), key)}')
    s = pd.Series({pd.Timestamp(o['date']): pd.to_numeric(o['value'], errors='coerce') for o in obs},
                  dtype=float).dropna().sort_index()
    if s.empty:
        raise ProviderError(f'FRED series {series_id} has no usable observations in that range.')
    s.name = series_id
    return s


# Risk-free proxies. DGS3MO is the 3-month US Treasury (daily, percent). The OECD 3-month
# interbank series are monthly and may lag or be discontinued — freshness is checked.
FRED_RF_SERIES = {
    'USD': 'DGS3MO', 'EUR': 'IR3TIB01EZM156N', 'GBP': 'IR3TIB01GBM156N', 'JPY': 'IR3TIB01JPM156N',
    'INR': 'IR3TIB01INM156N', 'AUD': 'IR3TIB01AUM156N', 'CAD': 'IR3TIB01CAM156N',
    'KRW': 'IR3TIB01KRM156N', 'MXN': 'IR3TIB01MXM156N', 'ZAR': 'IR3TIB01ZAM156N',
    'CHF': 'IR3TIB01CHM156N',
}
# Static fallbacks — editable assumptions, NOT live data.
DEFAULT_RF = {
    'USD': 0.040, 'INR': 0.065, 'EUR': 0.020, 'GBP': 0.040, 'JPY': 0.005, 'HKD': 0.035, 'SGD': 0.030,
    'CAD': 0.030, 'AUD': 0.036, 'CHF': 0.005, 'CNY': 0.017, 'KRW': 0.026, 'BRL': 0.140, 'MXN': 0.085,
    'ZAR': 0.075, 'TRY': 0.400, 'SAR': 0.050, 'TWD': 0.015, 'IDR': 0.055, 'THB': 0.016, 'MYR': 0.030,
    'PLN': 0.045, 'ILS': 0.042, 'SEK': 0.020, 'NOK': 0.040, 'DKK': 0.018, 'CLP': 0.050, 'COP': 0.090,
    'PHP': 0.055, 'EGP': 0.220, 'KWD': 0.035, 'QAR': 0.045, 'AED': 0.045,
}


def default_risk_free(currency: str) -> float:
    return DEFAULT_RF.get(currency, DEFAULT_RF['USD'])


def fetch_risk_free(currency: str, max_age_days: int = 120,
                    http_get: Callable = requests.get) -> tuple[float, str]:
    """(annual risk-free rate as a fraction, source label). Falls back to the static table."""
    series = FRED_RF_SERIES.get(currency)
    if series and get_key('FRED_API_KEY'):
        try:
            s = fred_series(series, start=_one_year_ago(),
                            http_get=http_get)
            if (pd.Timestamp.today().normalize() - s.index[-1]).days <= max_age_days:
                return float(s.iloc[-1]) / 100.0, f'FRED {series} ({s.index[-1].date()})'
        except ProviderError:
            pass
    return default_risk_free(currency), 'static assumption (editable)'


# FX fallback: FRED H.10 daily series. orientation 'per_usd' = local units per 1 USD.
FRED_FX = {
    'INR': ('DEXINUS', 'per_usd'), 'JPY': ('DEXJPUS', 'per_usd'), 'CNY': ('DEXCHUS', 'per_usd'),
    'KRW': ('DEXKOUS', 'per_usd'), 'BRL': ('DEXBZUS', 'per_usd'), 'MXN': ('DEXMXUS', 'per_usd'),
    'ZAR': ('DEXSFUS', 'per_usd'), 'SGD': ('DEXSIUS', 'per_usd'), 'TWD': ('DEXTAUS', 'per_usd'),
    'MYR': ('DEXMAUS', 'per_usd'), 'HKD': ('DEXHKUS', 'per_usd'), 'CAD': ('DEXCAUS', 'per_usd'),
    'CHF': ('DEXSZUS', 'per_usd'), 'NOK': ('DEXNOUS', 'per_usd'), 'SEK': ('DEXSDUS', 'per_usd'),
    'DKK': ('DEXDNUS', 'per_usd'), 'THB': ('DEXTHUS', 'per_usd'),
    'EUR': ('DEXUSEU', 'usd_per'), 'GBP': ('DEXUSUK', 'usd_per'), 'AUD': ('DEXUSAL', 'usd_per'),
    'NZD': ('DEXUSNZ', 'usd_per'),
}


def fred_usd_per_unit(currency: str, start: str, end: str, http_get: Callable = requests.get) -> pd.Series:
    """USD per 1 unit of ``currency`` from FRED (raises ProviderError if unsupported)."""
    if currency not in FRED_FX:
        raise ProviderError(f'FRED has no daily FX series configured for {currency}.')
    series, orient = FRED_FX[currency]
    s = fred_series(series, start, end, http_get=http_get)
    return (1.0 / s) if orient == 'per_usd' else s


# ---------------------------------------------------------------------- EIA ---
EIA_URL = 'https://api.eia.gov/v2/petroleum/pri/spt/data/'
EIA_SERIES = {'RWTC': 'WTI crude (Cushing)', 'RBRTE': 'Brent crude (Europe)'}


def eia_spot(start: str | None = None, length: int = 5000,
             series: tuple[str, ...] = ('RWTC', 'RBRTE'),
             http_get: Callable = requests.get) -> pd.DataFrame:
    """Daily spot prices, one column per series ($/bbl)."""
    key = _need('EIA_API_KEY')
    params: list[tuple[str, str]] = [('frequency', 'daily'), ('data[0]', 'value'),
                                     ('sort[0][column]', 'period'), ('sort[0][direction]', 'desc'),
                                     ('length', str(length))]
    params += [('facets[series][]', s) for s in series]
    if start:
        params.append(('start', start))
    # The key travels in a header so it can never end up in a logged URL.
    data = _get_json(EIA_URL, key, params, headers={'X-Api-Key': key}, http_get=http_get)
    rows = (data.get('response') or {}).get('data') or []
    if not rows:
        raise ProviderError('EIA returned no rows.')
    df = pd.DataFrame(rows)
    df['value'] = pd.to_numeric(df['value'], errors='coerce')
    wide = df.pivot_table(index='period', columns='series', values='value').sort_index()
    wide.index = pd.to_datetime(wide.index)
    return wide


# ------------------------------------------------------------- OilPriceAPI ---
OILPRICE_URL = 'https://api.oilpriceapi.com/v1/prices/latest'
OILPRICE_CODES = {'WTI_USD': 'WTI crude', 'BRENT_CRUDE_USD': 'Brent crude', 'NATURAL_GAS_USD': 'Natural gas'}


def oilprice_latest(codes: tuple[str, ...] = tuple(OILPRICE_CODES),
                    http_get: Callable = requests.get) -> pd.DataFrame:
    """Latest spot prices (one request regardless of how many codes, ≤ 20)."""
    key = _need('OILPRICEAPI_API_KEY')
    data = _get_json(OILPRICE_URL, key, {'by_code': ','.join(codes)},
                     headers={'Authorization': f'Token {key}'}, http_get=http_get)
    body = data.get('data') or {}
    prices = body.get('prices') if isinstance(body, dict) and 'prices' in body else [body]
    rows = [{'code': p.get('code'), 'name': OILPRICE_CODES.get(p.get('code'), p.get('code')),
             'price': p.get('price'), 'currency': p.get('currency'), 'unit': p.get('unit'),
             'updated': p.get('updated_at') or p.get('created_at')}
            for p in prices if p and p.get('price') is not None]
    if not rows:
        raise ProviderError('OilPriceAPI returned no current prices (data may be stale for these codes).')
    return pd.DataFrame(rows)


# ------------------------------------------- US price gap-fillers (tiny quotas) ---
def _is_us_symbol(symbol: str) -> bool:
    return bool(symbol) and symbol.replace('-', '').isalnum() and '.' not in symbol and '=' not in symbol


def polygon_daily(symbol: str, start: str, end: str, http_get: Callable = requests.get) -> pd.Series:
    key = _need('POLYGON_API_KEY')
    url = f'https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/day/{start}/{end}'
    data = _get_json(url, key, {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': key},
                     http_get=http_get)
    res = data.get('results') or []
    if not res:
        raise ProviderError(f'Polygon returned no bars for {symbol}.')
    s = pd.Series({pd.Timestamp(r['t'], unit='ms').normalize(): float(r['c']) for r in res}).sort_index()
    s.name = symbol
    return s


def alphavantage_daily(symbol: str, start: str, end: str, http_get: Callable = requests.get) -> pd.Series:
    key = _need('ALPHAVANTAGE_API_KEY')
    data = _get_json('https://www.alphavantage.co/query', key,
                     {'function': 'TIME_SERIES_DAILY', 'symbol': symbol, 'outputsize': 'compact',
                      'apikey': key}, http_get=http_get)
    note = data.get('Information') or data.get('Note') or data.get('Error Message')
    ts = data.get('Time Series (Daily)')
    if not ts:
        raise ProviderError(f'Alpha Vantage: {redact(note or "no data", key)}')
    s = pd.Series({pd.Timestamp(d): float(v['4. close']) for d, v in ts.items()}).sort_index()
    s = s.loc[start:end]
    if s.empty:
        raise ProviderError(f'Alpha Vantage has no bars for {symbol} in that range (compact = last ~100 days).')
    s.name = symbol
    return s


def fmp_daily(symbol: str, start: str, end: str, http_get: Callable = requests.get) -> pd.Series:
    key = _need('FMP_API_KEY')
    data = _get_json('https://financialmodelingprep.com/stable/historical-price-eod/light', key,
                     {'symbol': symbol, 'from': start, 'to': end, 'apikey': key}, http_get=http_get)
    if not isinstance(data, list) or not data:
        msg = data.get('Error Message') if isinstance(data, dict) else 'no data'
        raise ProviderError(f'FMP: {redact(msg or "no data", key)}')
    s = pd.Series({pd.Timestamp(r['date']): float(r['price']) for r in data}).sort_index()
    s.name = symbol
    return s


GAP_FILLERS = (('polygon', 'POLYGON_API_KEY', polygon_daily),
               ('fmp', 'FMP_API_KEY', fmp_daily),
               ('alphavantage', 'ALPHAVANTAGE_API_KEY', alphavantage_daily))
GAP_FILL_MAX = 8        # never spend more than this many symbols' worth of free quota per run


def fill_us_gaps(symbols: list[str], start: str, end: str, max_symbols: int = GAP_FILL_MAX,
                 sleep: Callable[[float], None] = time.sleep) -> tuple[pd.DataFrame, dict[str, str]]:
    """Try configured providers for US symbols Yahoo could not supply.

    Returns (prices, source-per-symbol). Non-US-style symbols are skipped because the free
    tiers only cover US equities. Failures are silent per symbol (reported by the caller).
    """
    out: dict[str, pd.Series] = {}
    source: dict[str, str] = {}
    candidates = [s for s in symbols if _is_us_symbol(s)][:max_symbols]
    for sym in candidates:
        for name, key_name, fn in GAP_FILLERS:
            if not get_key(key_name):
                continue
            try:
                series = fn(sym, start, end)
                if len(series) >= 20:
                    out[sym], source[sym] = series, name
                    break
            except ProviderError:
                continue
            finally:
                sleep(0.0)          # hook for rate-limit pacing in deployments (tests inject a no-op)
    return pd.DataFrame(out), source


def probe_connection(provider: str) -> tuple[bool, str]:
    """Tiny live probe for the Settings page. Returns (ok, message) — never raises."""
    try:
        if provider == 'FRED_API_KEY':
            s = fred_series('DGS3MO', start=_one_year_ago())
            return True, f'OK — latest 3M T-bill {s.iloc[-1]:.2f}% ({s.index[-1].date()})'
        if provider == 'EIA_API_KEY':
            df = eia_spot(length=4)
            return True, f'OK — latest spot date {df.index.max().date()}'
        if provider == 'OILPRICEAPI_API_KEY':
            df = oilprice_latest(('WTI_USD',))
            return True, f'OK — WTI {df.iloc[0]["price"]}'
        if provider == 'POLYGON_API_KEY':
            polygon_daily('AAPL', _one_year_ago(), date.today().isoformat())
            return True, 'OK — AAPL daily bars returned'
        if provider == 'ALPHAVANTAGE_API_KEY':
            alphavantage_daily('AAPL', '2000-01-01', date.today().isoformat())
            return True, 'OK — AAPL daily bars returned (uses 1 of ~25 daily requests)'
        if provider == 'FMP_API_KEY':
            fmp_daily('AAPL', _one_year_ago(), date.today().isoformat())
            return True, 'OK — AAPL end-of-day prices returned'
        return False, 'No test is defined for this key.'
    except MissingKey as exc:
        return False, str(exc)
    except ProviderError as exc:
        return False, str(exc)
    except Exception as exc:  # noqa: BLE001
        return False, redact(f'Unexpected error: {type(exc).__name__}', get_key(provider))
