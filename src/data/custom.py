"""Custom price upload for venues with no free data source (ADX, DFM, MCX, DCE, ZCE, …).

Accepted layout: a CSV with a date column (first column, or one named Date/date/DATE) and one
column of prices per instrument. Prices must be positive, in a single currency (chosen by the
user as the base currency). Nothing is guessed: unusable columns are reported and excluded.
"""
from __future__ import annotations

import io

import pandas as pd

MAX_BYTES = 5 * 1024 * 1024
MAX_COLUMNS = 300
MIN_ROWS = 30


class CustomDataError(ValueError):
    """A user-presentable problem with an uploaded file."""


def parse_price_csv(raw: bytes) -> tuple[pd.DataFrame, list[str]]:
    """Return (prices indexed by date, notes). Raises :class:`CustomDataError`."""
    if not raw:
        raise CustomDataError('The file is empty.')
    if len(raw) > MAX_BYTES:
        raise CustomDataError(f'The file is larger than {MAX_BYTES // (1024 * 1024)} MB.')
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:  # noqa: BLE001 - pandas raises many parser types
        raise CustomDataError(f'The file could not be read as CSV ({type(exc).__name__}).') from exc
    if df.shape[1] < 3:
        raise CustomDataError('Need a date column plus at least two price columns.')
    date_col = next((c for c in df.columns if str(c).strip().lower() in ('date', 'datetime', 'time')),
                    df.columns[0])
    dates = pd.to_datetime(df[date_col], errors='coerce')
    if dates.notna().mean() < 0.9:
        raise CustomDataError(f'Column “{date_col}” does not look like dates.')
    df = df.drop(columns=[date_col]).set_index(dates).sort_index()
    df = df[df.index.notna()]
    df = df[~df.index.duplicated(keep='last')]
    notes: list[str] = []
    keep = {}
    for col in df.columns:
        s = pd.to_numeric(df[col], errors='coerce')
        name = str(col).strip().upper()
        if not name or s.notna().sum() < MIN_ROWS:
            notes.append(f'Column “{col}” skipped: fewer than {MIN_ROWS} numeric rows.')
        elif (s.dropna() <= 0).any():
            notes.append(f'Column “{col}” skipped: contains zero or negative prices.')
        else:
            keep[name] = s
    if len(keep) < 2:
        raise CustomDataError('Fewer than two usable price columns were found.')
    if len(keep) > MAX_COLUMNS:
        raise CustomDataError(f'At most {MAX_COLUMNS} instruments are supported (found {len(keep)}).')
    out = pd.DataFrame(keep).ffill(limit=5)
    if len(out) < MIN_ROWS:
        raise CustomDataError(f'Need at least {MIN_ROWS} dated rows (found {len(out)}).')
    out.index = pd.DatetimeIndex(out.index).tz_localize(None).normalize()
    return out, notes


def custom_universe(prices: pd.DataFrame, currency: str) -> pd.DataFrame:
    """A universe frame (same columns as the venue universes) for uploaded instruments."""
    from .universe_live import COLUMNS
    rows = [{'venue': 'CUSTOM', 'market': 'Custom upload', 'country': 'Custom', 'yahoo': c, 'symbol': c,
             'name': c, 'sector': 'Custom', 'currency': currency, 'market_cap': float('nan'),
             'market_cap_bn_usd': float('nan'), 'rank': i + 1, 'asset_class': 'Custom',
             'source': 'custom upload'} for i, c in enumerate(prices.columns)]
    return pd.DataFrame(rows, columns=COLUMNS)
