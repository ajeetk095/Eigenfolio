"""
Live + historical financial data integration (Environment B data feed).

Yahoo Finance is a best-effort public source, not a guaranteed uptime API.
The loader tolerates yfinance's changing MultiIndex layouts, retries missing
symbols individually, and never invents prices for unavailable observations.
Market responses are cached for two hours to limit requests and keep the app
responsive; pressing Refresh bypasses the cache.
"""
from __future__ import annotations

import hashlib
import time
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

from ..config import DATA_SOURCE_LABEL

_CACHE: dict = {}
CACHE_TTL_SECONDS = 7200          # 2-hour quote sync/cache window
HIST_CACHE_TTL_SECONDS = 7200     # 2-hour historical price sync/cache window


class DataFetchError(RuntimeError):
    """Raised when a market-data source fails or returns unusable data."""


def _cache_get(key: str, ttl: int):
    item = _CACHE.get(key)
    if item and (time.time() - item['t']) < ttl:
        return item['data']
    return None


def _cache_put(key: str, data):
    _CACHE[key] = {'data': data, 't': time.time()}


def _extract_close(raw: pd.DataFrame | None, tickers: list[str]) -> pd.DataFrame:
    """Normalize yfinance Close output across single/multi-ticker layouts."""
    if raw is None or raw.empty:
        return pd.DataFrame(index=pd.DatetimeIndex([]), columns=tickers, dtype=float)

    close = None
    if isinstance(raw.columns, pd.MultiIndex):
        # yfinance may return either (Price, Ticker) or (Ticker, Price).
        for level in range(raw.columns.nlevels):
            if 'Close' in raw.columns.get_level_values(level):
                try:
                    close = raw.xs('Close', axis=1, level=level, drop_level=True)
                    break
                except (KeyError, ValueError):
                    continue
        if isinstance(close, pd.Series):
            close = close.to_frame()
        if close is None:
            selected = {}
            for ticker in tickers:
                for col in raw.columns:
                    parts = tuple(str(part) for part in col)
                    if ticker in parts and 'Close' in parts:
                        selected[ticker] = raw[col]
                        break
            close = pd.DataFrame(selected, index=raw.index)
    elif 'Close' in raw.columns:
        close = raw[['Close']].rename(columns={'Close': tickers[0]}) if len(tickers) == 1 else None
    elif len(tickers) == 1 and raw.shape[1] == 1:
        close = raw.rename(columns={raw.columns[0]: tickers[0]})
    else:
        close = raw.reindex(columns=tickers)

    if close is None:
        return pd.DataFrame(index=raw.index, columns=tickers, dtype=float)
    if isinstance(close, pd.Series):
        close = close.to_frame(name=tickers[0])
    close.columns = [str(c) for c in close.columns]
    if len(tickers) == 1 and tickers[0] not in close.columns and close.shape[1] == 1:
        close.columns = tickers
    return close.reindex(columns=tickers).apply(pd.to_numeric, errors='coerce')


def _download_history(tickers: list[str], start: str, end_exclusive: str,
                      retry_limit: int | None = None) -> pd.DataFrame:
    """Bulk download, then recover missing ticker columns with individual requests.

    ``retry_limit`` bounds the number of per-ticker retries so that large
    universes (100+ symbols) cannot trigger hundreds of sequential requests.
    """
    import yfinance as yf

    try:
        raw = yf.download(
            tickers, start=start, end=end_exclusive, auto_adjust=True,
            progress=False, threads=False, timeout=20, group_by='column',
        )
        prices = _extract_close(raw, tickers)
    except Exception:
        prices = pd.DataFrame(columns=tickers, dtype=float)

    missing = [t for t in tickers if t not in prices or prices[t].notna().sum() == 0]
    if retry_limit is not None:
        missing = missing[:retry_limit]
    for ticker in missing:
        try:
            raw_one = yf.download(
                ticker, start=start, end=end_exclusive, auto_adjust=True,
                progress=False, threads=False, timeout=20,
            )
            one = _extract_close(raw_one, [ticker])
            if one[ticker].notna().any():
                prices[ticker] = one[ticker]
        except Exception:
            continue
    return prices.reindex(columns=tickers).sort_index()


def fetch_price_history(tickers: list[str], start: str, end: str,
                        force_refresh: bool = False) -> dict:
    """Download adjusted daily closes; ``end`` is treated as inclusive.

    Results are cached for two hours. ``force_refresh=True`` bypasses the cache.
    Returns ``{'prices': DataFrame, 'fetched_at': ISO timestamp, 'source': label}``.
    """
    key = 'hist-v3:' + hashlib.md5(
        f"{sorted(tickers)}|{start}|{end}".encode(),
        usedforsecurity=False).hexdigest()
    if not force_refresh:
        cached = _cache_get(key, HIST_CACHE_TTL_SECONDS)
        if cached is not None:
            return cached

    try:
        # Yahoo's end parameter is exclusive; callers and app config use inclusive dates.
        end_exclusive = (date.fromisoformat(end) + timedelta(days=1)).isoformat()
        prices = _download_history(tickers, start, end_exclusive)
        prices = prices.loc[:, [t for t in tickers if t in prices.columns]]
        prices.index = pd.to_datetime(prices.index).tz_localize(None)
        prices = prices[~prices.index.duplicated(keep='last')].sort_index()
        prices = prices.dropna(how='all')
        missing = [t for t in tickers if t not in prices or prices[t].notna().sum() == 0]
        if prices.empty or missing:
            suffix = f" No usable history for: {', '.join(missing)}." if missing else ''
            raise DataFetchError(
                'Yahoo Finance returned no usable historical prices.' + suffix +
                ' Check the connection and retry; market-data access can be temporarily limited.')
        prices = prices.reindex(columns=tickers)
    except DataFetchError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise DataFetchError(
            f'Market-data download failed ({type(exc).__name__}). '
            'Yahoo Finance may be temporarily unavailable — please retry.') from None

    payload = {
        'prices': prices,
        'fetched_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'source': DATA_SOURCE_LABEL,
    }
    _cache_put(key, payload)
    return payload


def fetch_latest_quotes(tickers: list[str],
                        force_refresh: bool = False,
                        ttl: int = CACHE_TTL_SECONDS) -> dict:
    """Return latest available delayed/end-of-day quotes from recent price history.

    Quotes are cached for ``ttl`` seconds (two hours by default) unless
    force_refresh is requested. Yahoo Finance does not guarantee real-time data;
    timestamps describe retrieval time.
    """
    key = 'quotes-v3:' + hashlib.md5(str(sorted(tickers)).encode(),
                                    usedforsecurity=False).hexdigest()
    if not force_refresh:
        cached = _cache_get(key, ttl)
        if cached is not None:
            return cached

    try:
        import yfinance as yf
    except Exception:  # noqa: BLE001
        raise DataFetchError('yfinance is not installed in this environment.') from None

    try:
        raw = yf.download(tickers, period='10d', auto_adjust=True, progress=False,
                          threads=False, timeout=20, group_by='column')
        recent = _extract_close(raw, tickers)
    except Exception:
        recent = pd.DataFrame(columns=tickers, dtype=float)

    rows, errors = [], []
    fallback_budget = 15          # bound slow per-ticker lookups for big universes
    for ticker in tickers:
        series = recent[ticker].dropna() if ticker in recent else pd.Series(dtype=float)
        last = float(series.iloc[-1]) if len(series) else None
        prev = float(series.iloc[-2]) if len(series) > 1 else None

        if last is None and fallback_budget > 0:
            fallback_budget -= 1
            try:
                info = yf.Ticker(ticker).fast_info
                last = info.get('last_price')
                prev = info.get('previous_close')
                last = float(last) if last is not None else None
                prev = float(prev) if prev is not None else None
            except Exception:
                pass
        if last is None:
            errors.append(ticker)
            continue
        rows.append({
            'Ticker': ticker,
            'Last Price': last,
            'Prev Close': prev if prev is not None else np.nan,
            'Change %': (last / prev - 1.0) * 100 if prev else np.nan,
        })

    if not rows:
        raise DataFetchError(
            'Latest quotes are temporarily unavailable from Yahoo Finance. '
            'Historical prices may still be available; retry after the cache interval.')

    payload = {
        'quotes': pd.DataFrame(rows),
        'failed_tickers': errors,
        'fetched_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'source': DATA_SOURCE_LABEL,
    }
    _cache_put(key, payload)
    return payload


def fetch_price_history_partial(tickers: list[str], start: str, end: str,
                                force_refresh: bool = False,
                                chunk_size: int = 40,
                                progress=None) -> dict:
    """Download adjusted closes for large universes, tolerating missing symbols.

    Unlike :func:`fetch_price_history` this never raises because *some* symbols
    are unavailable (delisted, renamed, rate-limited); those are reported in
    ``failed`` instead. It raises :class:`DataFetchError` only when nothing at
    all could be downloaded. Each chunk is cached independently for two hours.

    ``progress`` is an optional callable ``progress(fraction, message)``.
    """
    from ..security import MAX_TICKERS, InputValidationError, _TICKER_RE, validate_date_range
    requested = list(dict.fromkeys(tickers))
    rejected = [t for t in requested if not (isinstance(t, str) and _TICKER_RE.match(t))]
    tickers = [t for t in requested if t not in rejected]
    if not tickers:
        raise DataFetchError('No valid symbols were requested.')
    if len(tickers) > MAX_TICKERS:
        raise DataFetchError(f'Too many symbols requested ({len(tickers)}); the limit is {MAX_TICKERS}.')
    try:
        start, end = validate_date_range(start, end)
    except InputValidationError as exc:
        raise DataFetchError(str(exc)) from exc
    end_exclusive = (date.fromisoformat(end) + timedelta(days=1)).isoformat()
    chunks = [tickers[i:i + chunk_size] for i in range(0, len(tickers), chunk_size)]
    frames, fetched_stamps = [], []
    for n, chunk in enumerate(chunks, start=1):
        if progress:
            progress((n - 1) / len(chunks), f'Downloading prices ({n}/{len(chunks)})…')
        key = 'histp-v1:' + hashlib.md5(
            f"{sorted(chunk)}|{start}|{end}".encode(), usedforsecurity=False).hexdigest()
        payload = None if force_refresh else _cache_get(key, HIST_CACHE_TTL_SECONDS)
        if payload is None:
            try:
                frame = _download_history(chunk, start, end_exclusive, retry_limit=5)
                frame.index = pd.to_datetime(frame.index).tz_localize(None)
                frame = frame[~frame.index.duplicated(keep='last')].sort_index()
            except Exception:  # noqa: BLE001
                frame = pd.DataFrame(columns=chunk, dtype=float)
            payload = {'prices': frame,
                       'fetched_at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
            if frame.notna().any().any():      # never cache a fully failed chunk
                _cache_put(key, payload)
        frames.append(payload['prices'])
        fetched_stamps.append(payload['fetched_at'])
    if progress:
        progress(1.0, 'Download complete.')

    prices = pd.concat(frames, axis=1, sort=True) if frames else pd.DataFrame()
    prices = prices.loc[:, ~prices.columns.duplicated()].dropna(how='all').sort_index()
    usable = [t for t in tickers if t in prices and prices[t].notna().sum() > 0]
    failed = [t for t in tickers if t not in usable] + rejected
    if not usable:
        raise DataFetchError(
            'Yahoo Finance returned no usable prices for the selected universe. '
            'Check the connection and retry; market-data access can be temporarily limited.')
    return {
        'prices': prices[usable],
        'failed': failed,
        'fetched_at': max(fetched_stamps),
        'source': DATA_SOURCE_LABEL,
    }


def clear_provider_cache() -> int:
    """Drop every cached provider response; returns the number of entries removed."""
    n = len(_CACHE)
    _CACHE.clear()
    return n
