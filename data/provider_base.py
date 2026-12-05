"""Provider abstraction layer (Deliverable 4).

One interface, many adapters. All providers implement get_ohlcv/get_fundamentals/
get_macro/get_commodity. Missing keys degrade gracefully (feature off, never crash).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pandas as pd


@dataclass
class ProviderCapabilities:
    intraday: bool = False
    eod: bool = True
    fundamentals: bool = False
    news: bool = False
    asset_classes: List[str] = field(default_factory=list)
    regions: List[str] = field(default_factory=list)


class ProviderError(Exception):
    """Raised when a provider cannot fulfil a request."""


class BaseProvider(ABC):
    id: str = "base"
    name: str = "Base Provider"
    key_required: bool = False
    priority: int = 99

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key

    def is_available(self) -> bool:
        return (not self.key_required) or bool(self.api_key)

    @abstractmethod
    def get_ohlcv(self, symbols: List[str], start: str, end: str,
                  interval: str = "1D") -> pd.DataFrame:
        ...

    def get_fundamentals(self, symbol: str) -> Dict[str, Any]:
        raise ProviderError(f"{self.name} does not support fundamentals")

    def get_macro(self, series: str, start: str, end: str) -> pd.DataFrame:
        raise ProviderError(f"{self.name} does not support macro series")

    def get_commodity(self, series: str, start: str, end: str) -> pd.DataFrame:
        raise ProviderError(f"{self.name} does not support commodities")

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities()
