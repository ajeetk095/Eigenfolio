"""Yahoo Finance adapter wrapping the existing loader (no internals changed)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

from ..provider_base import BaseProvider, ProviderCapabilities
from src.data.loader import DataFetchError, fetch_price_history


class YFinanceProvider(BaseProvider):
    id = "yfinance"
    name = "Yahoo Finance"
    key_required = False
    priority = 1

    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)

    def is_available(self) -> bool:
        return True

    def get_ohlcv(self, symbols: List[str], start: str, end: str,
                  interval: str = "1D") -> pd.DataFrame:
        try:
            payload = fetch_price_history(symbols, start, end)
            return payload["prices"]
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(str(exc)) from exc

    def get_fundamentals(self, symbol: str) -> Dict[str, Any]:
        try:
            import yfinance as yf
            info = yf.Ticker(symbol).info or {}
            return info
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(str(exc)) from exc

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            intraday=True, eod=True, fundamentals=True, news=False,
            asset_classes=["equities", "etfs", "indices", "fx", "crypto", "commodities"],
            regions=["global"],
        )
