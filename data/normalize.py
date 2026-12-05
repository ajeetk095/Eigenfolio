"""Ticker normalization, suffix handling, FX conversion, corporate actions.

Handles suffixes: .NS .BO .T .HK .L .DE .PA .SW .SA .KS .TW .AX .TO .V
.MX .IS .ST .OL .CO .HE .VI .WA .PR .AT
"""
from __future__ import annotations

from typing import Dict, Tuple

SUFFIX_MAP: Dict[str, str] = {
    ".NS": "IN", ".BO": "IN", ".T": "JP", ".HK": "HK", ".L": "GB",
    ".DE": "DE", ".PA": "FR", ".SW": "CH", ".SA": "BR", ".KS": "KR",
    ".TW": "TW", ".AX": "AU", ".TO": "CA", ".V": "CA", ".MX": "MX",
    ".IS": "TR", ".ST": "SE", ".OL": "NO", ".CO": "DK", ".HE": "FI",
    ".VI": "AT", ".WA": "PL", ".PR": "CZ", ".AT": "GR",
}

CURRENCY_BY_SUFFIX: Dict[str, str] = {
    ".NS": "INR", ".BO": "INR", ".T": "JPY", ".HK": "HKD", ".L": "GBP",
    ".DE": "EUR", ".PA": "EUR", ".SW": "CHF", ".SA": "BRL", ".KS": "KRW",
    ".TW": "TWD", ".AX": "AUD", ".TO": "CAD", ".V": "CAD", ".MX": "MXN",
    ".IS": "TRY", ".ST": "SEK", ".OL": "NOK", ".CO": "DKK", ".HE": "EUR",
    ".VI": "EUR", ".WA": "PLN", ".PR": "CZK", ".AT": "EUR",
}


def split_suffix(ticker: str) -> Tuple[str, str]:
    t = ticker.strip().upper()
    for suf in SUFFIX_MAP:
        if t.endswith(suf):
            return t[: -len(suf)], suf
    return t, ""


def country_for(ticker: str) -> str:
    _, suf = split_suffix(ticker)
    return SUFFIX_MAP.get(suf, "US")


def currency_for(ticker: str) -> str:
    _, suf = split_suffix(ticker)
    return CURRENCY_BY_SUFFIX.get(suf, "USD")


def normalize_ticker(ticker: str) -> str:
    """Uppercase, strip whitespace, keep suffix."""
    return ticker.strip().upper()


def fx_convert(amount: float, from_ccy: str, to_ccy: str, rates: dict) -> float:
    """Convert using a rates dict {ccy: rate vs base}. Stub; real rates from provider."""
    if from_ccy == to_ccy:
        return amount
    r_from = rates.get(from_ccy, 1.0)
    r_to = rates.get(to_ccy, 1.0)
    return amount * (r_to / r_from) if r_from else amount
