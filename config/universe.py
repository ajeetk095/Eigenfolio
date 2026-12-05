"""Canonical 48-venue market universe configuration.

Each venue defines: exchange_id, name, country, region, timezone,
trading_calendar, currency, asset_classes, default benchmark,
and sector taxonomy = GICS-11.

Country/sector/company lists are derived from this config, never
hard-coded inline in pages. Backward compatible: re-exports the
legacy MARKETS dict shape for src/data/universe consumers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

GICS11: Tuple[str, ...] = (
    "Energy", "Materials", "Industrials", "Consumer Discretionary",
    "Consumer Staples", "Health Care", "Financials", "Information Technology",
    "Communication Services", "Utilities", "Real Estate",
)

REGIONS: Tuple[str, ...] = (
    "US/UK/Europe", "Asia-Pacific", "Americas", "Middle East/Africa",
)


@dataclass(frozen=True)
class Venue:
    exchange_id: int
    name: str
    country: str            # ISO-3166 alpha-2
    region: str
    timezone: str           # IANA tz
    trading_calendar: str   # calendar key (e.g. "XNYS", "XNSE")
    currency: str           # ISO-4217
    asset_classes: Tuple[str, ...]
    default_benchmark: str  # ticker symbol
    sectors: Tuple[str, ...] = field(default_factory=lambda: GICS11)


# ---------------------------------------------------------------------------
# 48 venues (grouped by region, in the order given in the spec)
# ---------------------------------------------------------------------------
VENUES: Dict[int, Venue] = {
    # US/UK/Europe
    1:  Venue(1,  "ICE (US/UK/EU)", "US", "US/UK/Europe", "America/New_York", "XNYS", "USD",
              ("Equities", "Futures", "Options"), "^GSPC",
              ("Energy", "Materials", "Industrials", "Consumer Discretionary", "Consumer Staples",
               "Health Care", "Financials", "Information Technology", "Communication Services",
               "Utilities", "Real Estate")),
    2:  Venue(2,  "CME Group", "US", "US/UK/Europe", "America/Chicago", "XCME", "USD",
              ("Futures", "Options", "Indices"), "^GSPC"),
    6:  Venue(6,  "Euronext (Pan-EU)", "FR", "US/UK/Europe", "Europe/Paris", "XPAR", "EUR",
              ("Equities", "ETFs", "Derivatives"), "^FCHI"),
    7:  Venue(7,  "Deutsche Börse", "DE", "US/UK/Europe", "Europe/Berlin", "XETR", "EUR",
              ("Equities", "Derivatives", "Power/Gas"), "^GDAXI"),
    8:  Venue(8,  "LSEG", "GB", "US/UK/Europe", "Europe/London", "XLON", "GBP",
              ("Equities", "Fixed Income", "FX", "Clearing"), "^FTSE"),
    13: Venue(13, "Nasdaq (US/Nordic)", "US", "US/UK/Europe", "America/New_York", "XNAS", "USD",
              ("Equities", "Derivatives", "Commodities"), "^NDX"),
    42: Venue(42, "Vienna Stock Exchange", "AT", "US/UK/Europe", "Europe/Vienna", "XWBO", "EUR",
              ("Equities",), "^ATX"),
    43: Venue(43, "Bolsa de Madrid / BME", "ES", "US/UK/Europe", "Europe/Madrid", "XMAD", "EUR",
              ("Equities", "Derivatives"), "^IBEX"),
    41: Venue(41, "Athens Stock Exchange / ATHEX", "GR", "US/UK/Europe", "Europe/Athens", "ASEX", "EUR",
              ("Equities",), "GD.AT"),
    29: Venue(29, "Warsaw Stock Exchange / GPW", "PL", "US/UK/Europe", "Europe/Warsaw", "XWAR", "PLN",
              ("Equities", "Derivatives"), "WIG20"),
    22: Venue(22, "SIX Swiss Exchange", "CH", "US/UK/Europe", "Europe/Zurich", "XSWX", "CHF",
              ("Equities", "Derivatives"), "^SSMI"),
    # Asia-Pacific
    3:  Venue(3,  "NSE India", "IN", "Asia-Pacific", "Asia/Kolkata", "XNSE", "INR",
              ("Equities", "Currency", "Debt", "Commodity Derivatives"), "^NSEI"),
    4:  Venue(4,  "BSE India", "IN", "Asia-Pacific", "Asia/Kolkata", "XBOM", "INR",
              ("Equities", "Bullion", "Base Metals", "Energy", "Agri"), "^BSESN"),
    5:  Venue(5,  "JPX", "JP", "Asia-Pacific", "Asia/Tokyo", "XTKS", "JPY",
              ("Equities", "Derivatives", "Commodities"), "^N225"),
    9:  Venue(9,  "HKEX", "HK", "Asia-Pacific", "Asia/Hong_Kong", "XHKG", "HKD",
              ("Equities", "Base Metals"), "^HSI"),
    10: Venue(10, "SGX", "SG", "Asia-Pacific", "Asia/Singapore", "XSES", "SGD",
              ("Equities", "Iron Ore", "Rubber", "Freight", "Energy", "FX"), "^STI"),
    14: Venue(14, "Bursa Malaysia", "MY", "Asia-Pacific", "Asia/Kuala_Lumpur", "XKLS", "MYR",
              ("Equities", "Crude Palm Oil"), "^KLSE"),
    17: Venue(17, "ASX", "AU", "Asia-Pacific", "Australia/Sydney", "XASX", "AUD",
              ("Equities", "Electricity", "Grain", "Rates"), "^AXJO"),
    18: Venue(18, "KRX", "KR", "Asia-Pacific", "Asia/Seoul", "XKRX", "KRW",
              ("Equities", "Gold", "Oil", "Financial Derivatives"), "^KS11"),
    19: Venue(19, "SSE", "CN", "Asia-Pacific", "Asia/Shanghai", "XSHG", "CNY",
              ("Energy", "Banking", "Materials", "Manufacturing"), "000001.SS"),
    20: Venue(20, "SZSE", "CN", "Asia-Pacific", "Asia/Shanghai", "XSHE", "CNY",
              ("Manufacturing", "Tech", "Materials", "Consumer"), "399001.SZ"),
    23: Venue(23, "TWSE", "TW", "Asia-Pacific", "Asia/Taipei", "XTAI", "TWD",
              ("Semis", "Electronics", "Shipping", "Plastics"), "^TWII"),
    25: Venue(25, "IDX", "ID", "Asia-Pacific", "Asia/Jakarta", "XIDX", "IDR",
              ("Coal/Energy", "Palm Oil", "Banking", "Infra"), "^JKSE"),
    26: Venue(26, "SET", "TH", "Asia-Pacific", "Asia/Bangkok", "XBKK", "THB",
              ("Energy", "Petrochem", "Banking", "Tourism", "Agri"), "^SET.BK"),
    36: Venue(36, "PSE", "PH", "Asia-Pacific", "Asia/Manila", "XPHS", "PHP",
              ("Power/Utilities", "Conglomerates", "Banking", "Property"), "PSEI"),
    37: Venue(37, "HOSE", "VN", "Asia-Pacific", "Asia/Ho_Chi_Minh", "XSTC", "VND",
              ("Multi-sector Equity",), "VNINDEX"),
    45: Venue(45, "MCX", "IN", "Asia-Pacific", "Asia/Kolkata", "XMCX", "INR",
              ("Bullion", "Base Metals", "Crude", "Gas", "Agri"), "CRUDEOIL"),
    46: Venue(46, "DCE", "CN", "Asia-Pacific", "Asia/Shanghai", "XDCE", "CNY",
              ("Agri", "Plastics/Petchem", "Ferrous/Energy"), "DCE"),
    47: Venue(47, "ZCE", "CN", "Asia-Pacific", "Asia/Shanghai", "XZCE", "CNY",
              ("Agri", "Chemicals", "Thermal Coal"), "ZCE"),
    48: Venue(48, "SHFE & INE", "CN", "Asia-Pacific", "Asia/Shanghai", "XSGE", "CNY",
              ("Base/Precious Metals", "Rubber", "Steel", "Crude"), "SHFE"),
    # Americas
    11: Venue(11, "B3", "BR", "Americas", "America/Sao_Paulo", "BVMF", "BRL",
              ("Equities", "Agri/Energy/Financial Futures"), "^BVSP"),
    12: Venue(12, "TMX", "CA", "Americas", "America/Toronto", "XTSE", "CAD",
              ("Equities", "Energy/Mining/Financials", "Derivatives"), "^GSPTSE"),
    24: Venue(24, "BMV", "MX", "Americas", "America/Mexico_City", "XMEX", "MXN",
              ("Materials", "Telecom", "Consumer", "Energy", "Finance"), "^MXX"),
    33: Venue(33, "Bolsa de Santiago", "CL", "Americas", "America/Santiago", "XSGO", "CLP",
              ("Mining", "Utilities", "Retail", "Banking"), "IPSA"),
    34: Venue(34, "BVC", "CO", "Americas", "America/Bogota", "XBOG", "COP",
              ("Oil & Gas", "Banking", "Utilities", "Construction"), "COLCAP"),
    35: Venue(35, "BVL", "PE", "Americas", "America/Lima", "XLIM", "PEN",
              ("Mining/Metals", "Banking", "Consumer"), "^SPBLPGPT"),
    # Middle East / Africa
    16: Venue(16, "JSE", "ZA", "Middle East/Africa", "Africa/Johannesburg", "XJSE", "ZAR",
              ("All Sectors", "Agri", "Metals", "Energy"), "^J203.JO"),
    21: Venue(21, "Tadawul", "SA", "Middle East/Africa", "Asia/Riyadh", "XSAU", "SAR",
              ("Energy", "Petrochem", "Banking", "Utilities"), "^TASI"),
    27: Venue(27, "ADX", "AE", "Middle East/Africa", "Asia/Dubai", "XADS", "AED",
              ("Energy", "Utility", "Financial"), "ADI"),
    28: Venue(28, "DFM", "AE", "Middle East/Africa", "Asia/Dubai", "DFM", "AED",
              ("Real Estate", "Banking", "Utilities", "Logistics"), "DFMGI"),
    31: Venue(31, "Boursa Kuwait", "KW", "Middle East/Africa", "Asia/Kuwait", "XKUW", "KWD",
              ("Banking", "Energy Services", "Telecom", "Industrials"), "BKP"),
    32: Venue(32, "QSE", "QA", "Middle East/Africa", "Asia/Qatar", "DSM", "QAR",
              ("Banking", "Energy/Petchem", "Industrials", "Transport"), "QSI"),
    38: Venue(38, "EGX", "EG", "Middle East/Africa", "Africa/Cairo", "XCAI", "EGP",
              ("Basic Resources", "Banking", "Real Estate", "Industrials"), "EGX30"),
    39: Venue(39, "NGX", "NG", "Middle East/Africa", "Africa/Lagos", "XNSA", "NGN",
              ("Oil & Gas", "Banking", "Cement", "Consumer"), "NGXASI"),
    40: Venue(40, "Casablanca", "MA", "Middle East/Africa", "Africa/Casablanca", "XCAS", "MAD",
              ("Mining", "Banking", "Telecom", "Construction"), "MASI"),
    44: Venue(44, "KASE", "KZ", "Middle East/Africa", "Asia/Almaty", "XKAZ", "KZT",
              ("Oil & Gas", "Uranium/Metals", "Banking", "FX"), "KASE"),
    30: Venue(30, "TASE", "IL", "Middle East/Africa", "Asia/Jerusalem", "XTAE", "ILS",
              ("Tech", "Energy/Gas", "Banking", "Derivatives"), "TA35"),
    15: Venue(15, "Borsa Istanbul", "TR", "Middle East/Africa", "Europe/Istanbul", "XIST", "TRY",
              ("Equities", "Debt", "Precious Metals", "Commodity/Energy Derivatives"), "XU100"),
}

assert len(VENUES) == 48, f"Expected 48 venues, got {len(VENUES)}"


def venues_by_region(region: str) -> List[Venue]:
    return [v for v in VENUES.values() if v.region == region]


def venues_by_country(country: str) -> List[Venue]:
    return [v for v in VENUES.values() if v.country == country]


def get_venue(exchange_id: int) -> Venue:
    if exchange_id not in VENUES:
        raise KeyError(f"Unknown exchange_id: {exchange_id}")
    return VENUES[exchange_id]


def all_countries() -> List[str]:
    return sorted({v.country for v in VENUES.values()})


def all_regions() -> List[str]:
    return list(REGIONS)


# Backward-compat shim: legacy MARKETS dict (US/IN) kept for src/data/universe
LEGACY_MARKETS: Dict[str, dict] = {
    "US": {"exchange_id": 13, "country": "US", "currency": "USD",
           "timezone": "America/New_York", "benchmark": "^NDX"},
    "IN": {"exchange_id": 3,  "country": "IN", "currency": "INR",
           "timezone": "Asia/Kolkata", "benchmark": "^NSEI"},
}
