"""Currency conversion so multi-market simulations are valid.

Mixing a USD stock, a JPY stock and a pence-quoted London stock in one portfolio is only
meaningful after converting every price series to **one base currency**. Returns computed on
unconverted prices ignore FX moves entirely, so this step is mandatory for multi-currency runs.

* Rates come from Yahoo Finance FX pairs (no key) with a FRED (H.10) fallback when a key is set.
* Sub-unit quotes (London pence ``GBp``, Tel Aviv agorot ``ILA``, Johannesburg cents ``ZAc``)
  are scaled to their major currency.
* A symbol whose currency has no usable FX history is *dropped and reported* — never converted
  with an invented rate.
"""
from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from .loader import DataFetchError, fetch_price_history_partial
from .markets import SUBUNITS, major_currency
from .providers import ProviderError, fred_usd_per_unit

DIRECT_MAJORS = {'EUR', 'GBP', 'AUD', 'NZD'}      # Yahoo quotes these as USD per unit (XXXUSD=X)
FILL_LIMIT = 5                                    # trading days a rate may be carried across a gap

SYMBOLS = {'USD': '$', 'INR': '₹', 'EUR': '€', 'GBP': '£', 'JPY': '¥', 'CNY': 'CN¥', 'HKD': 'HK$',
           'KRW': '₩', 'SGD': 'S$', 'AUD': 'A$', 'CAD': 'C$', 'CHF': 'CHF ', 'BRL': 'R$',
           'MXN': 'MX$', 'ZAR': 'R', 'TRY': '₺', 'TWD': 'NT$', 'ILS': '₪', 'SAR': 'SAR ',
           'IDR': 'Rp', 'THB': '฿', 'PLN': 'zł', 'PHP': '₱'}
BASE_CURRENCIES = ['USD', 'EUR', 'GBP', 'INR', 'JPY', 'CNY', 'HKD', 'SGD', 'AUD', 'CAD', 'CHF', 'BRL']


def currency_symbol(code: str) -> str:
    return SYMBOLS.get(code, f'{code} ')


def yahoo_fx_candidates(ccy: str) -> list[tuple[str, str]]:
    """(Yahoo symbol, orientation) in order of preference; 'usd_per' = USD per 1 unit."""
    if ccy in DIRECT_MAJORS:
        return [(f'{ccy}USD=X', 'usd_per'), (f'{ccy}=X', 'per_usd'), (f'USD{ccy}=X', 'per_usd')]
    return [(f'{ccy}=X', 'per_usd'), (f'USD{ccy}=X', 'per_usd'), (f'{ccy}USD=X', 'usd_per')]


def resolve_base_currency(base: str, quote_currencies) -> str:
    """'AUTO' → the single major currency of the selection, else USD."""
    if base and base != 'AUTO':
        return base
    majors = {major_currency(c) for c in quote_currencies if isinstance(c, str) and c}
    return majors.pop() if len(majors) == 1 else 'USD'


def usd_per_unit(currencies, start: str, end: str, force_refresh: bool = False,
                 fetch: Callable = fetch_price_history_partial,
                 fred: Callable = fred_usd_per_unit) -> tuple[pd.DataFrame, dict[str, str]]:
    """USD per 1 unit of each *major* currency, daily. Returns (rates, failures)."""
    need = sorted({major_currency(c) for c in currencies if c and major_currency(c) != 'USD'})
    out: dict[str, pd.Series] = {}
    pending = list(need)
    for rank in range(3):
        if not pending:
            break
        symbols = [yahoo_fx_candidates(c)[rank][0] for c in pending]
        try:
            got = fetch(symbols, start, end, force_refresh=force_refresh)['prices']
        except DataFetchError:
            got = pd.DataFrame()
        still = []
        for c in pending:
            sym, orient = yahoo_fx_candidates(c)[rank]
            series = got[sym].dropna() if sym in got else pd.Series(dtype=float)
            series = series[series > 0]
            if len(series) >= 20:
                out[c] = (1.0 / series) if orient == 'per_usd' else series
            else:
                still.append(c)
        pending = still
    failures: dict[str, str] = {}
    for c in pending:
        try:
            out[c] = fred(c, start, end)
        except ProviderError as exc:
            failures[c] = str(exc)
    rates = pd.DataFrame(out).sort_index() if out else pd.DataFrame()
    return rates, failures


def convert_to_base(prices: pd.DataFrame, quote_ccy: dict[str, str], base: str, start: str, end: str,
                    force_refresh: bool = False, fetch: Callable = fetch_price_history_partial,
                    fred: Callable = fred_usd_per_unit
                    ) -> tuple[pd.DataFrame, dict[str, str], list[str]]:
    """Convert every column of ``prices`` (local quote currency) to ``base``.

    ``quote_ccy`` maps column → quote currency code (sub-units allowed). Returns
    (converted prices, dropped {column: reason}, notes).
    """
    notes: list[str] = []
    dropped: dict[str, str] = {}
    cols = list(prices.columns)
    ccy = {c: quote_ccy.get(c) or 'USD' for c in cols}
    majors = {c: major_currency(ccy[c]) for c in cols}
    needs_fx = {m for m in majors.values() if m != base} | ({base} if base != 'USD' else set())
    rates = pd.DataFrame()
    failures: dict[str, str] = {}
    if needs_fx:
        rates, failures = usd_per_unit(needs_fx, start, end, force_refresh, fetch, fred)
        rates = rates.reindex(prices.index.union(rates.index)).sort_index().ffill(limit=FILL_LIMIT)
        rates = rates.reindex(prices.index).bfill(limit=FILL_LIMIT)
    base_usd = pd.Series(1.0, index=prices.index) if base == 'USD' else (
        rates[base] if base in rates else None)
    if base_usd is None:
        raise DataFetchError(f'No exchange-rate history for the base currency {base}; '
                             'choose another base currency (USD is always available).')
    converted = {}
    for col in cols:
        divisor = SUBUNITS.get(ccy[col], (None, 1.0))[1]
        m = majors[col]
        if m == base:
            factor = pd.Series(1.0 / divisor, index=prices.index)
        elif m == 'USD':
            factor = (1.0 / divisor) / base_usd
        elif m in rates and rates[m].notna().any():
            factor = (rates[m] / divisor) / base_usd
        else:
            dropped[col] = f'no {m}→{base} exchange-rate history' + (f' ({failures[m]})' if m in failures else '')
            continue
        converted[col] = prices[col] * factor
    if failures:
        notes.append('FX history unavailable for: ' + ', '.join(sorted(failures)))
    foreign = sorted({m for m in majors.values() if m != base})
    if foreign:
        notes.append(f'Prices converted to {base} at daily rates ({", ".join(foreign)}); '
                     f'gaps up to {FILL_LIMIT} trading days are carried forward.')
    return pd.DataFrame(converted, index=prices.index), dropped, notes
