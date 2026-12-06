"""API-key access that never leaks a key.

Keys are read from Streamlit secrets (``.streamlit/secrets.toml`` or the Cloud
secrets UI) and, as a fallback, from environment variables. Only *presence* is ever
shown in the UI; values are redacted from every error message.

Supported names (both ``FMP_API_KEY`` and ``[api_keys] FMP_API_KEY`` layouts work):
FRED_API_KEY, EIA_API_KEY, ALPHAVANTAGE_API_KEY, FMP_API_KEY, POLYGON_API_KEY,
OILPRICEAPI_API_KEY, and optionally TWELVEDATA_API_KEY.
"""
from __future__ import annotations

import os

KEY_NAMES = (
    'FRED_API_KEY', 'EIA_API_KEY', 'ALPHAVANTAGE_API_KEY', 'FMP_API_KEY',
    'POLYGON_API_KEY', 'OILPRICEAPI_API_KEY', 'TWELVEDATA_API_KEY',
)
# Accepted alternative spellings (e.g. the older .env.example used ALPHA_VANTAGE_API_KEY).
_ALIASES = {
    'ALPHAVANTAGE_API_KEY': ('ALPHA_VANTAGE_API_KEY',),
    'OILPRICEAPI_API_KEY': ('OILPRICE_API_KEY',),
    'TWELVEDATA_API_KEY': ('TWELVE_DATA_API_KEY',),
}


def _from_streamlit(name: str) -> str | None:
    try:
        import streamlit as st
        secrets = st.secrets
        if name in secrets:
            return str(secrets[name])
        for section in ('api_keys', 'keys', 'secrets'):
            if section in secrets and name in secrets[section]:
                return str(secrets[section][name])
    except Exception:  # noqa: BLE001 - no secrets file / not running in Streamlit
        return None
    return None


def get_key(name: str) -> str | None:
    """Return the key or None. Blank and placeholder values count as missing."""
    for candidate in (name, *_ALIASES.get(name, ())):
        value = _from_streamlit(candidate) or os.environ.get(candidate)
        if value:
            value = value.strip()
            if value and not value.lower().startswith(('your_', 'changeme', 'xxx', '<')):
                return value
    return None


def key_status() -> dict[str, bool]:
    """Which keys are configured. Never returns values."""
    return {name: get_key(name) is not None for name in KEY_NAMES}


def redact(text: str, *secrets: str | None) -> str:
    """Remove every known secret (and any api-key-looking query value) from ``text``."""
    import re
    out = str(text)
    for secret in secrets:
        if secret:
            out = out.replace(secret, '***')
    for name in KEY_NAMES:
        value = get_key(name)
        if value:
            out = out.replace(value, '***')
    return re.sub(r'(?i)(api[_-]?key|apikey|token)=[^&\s]+', r'\1=***', out)
