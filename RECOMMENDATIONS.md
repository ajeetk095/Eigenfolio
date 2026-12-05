# RECOMMENDATIONS — Extra Free Data APIs (Deliverable 10)

This table lists high-quality free market-data providers for expanding Eigenfolio's universe beyond Yahoo Finance.

| Category | Provider | Free Limits | Asset Classes | Regions | Key? | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Global Equities** | [Stooq](https://stooq.com) | Unlimited (CSV) | Equities, FX, Indices | Global | No | 2 (EOD) |
| | [Twelve Data](https://twelvedata.com) | 800 req/day | Equities, FX, Crypto | Global | Yes | 3 (Live) |
| | [Tiingo](https://tiingo.com) | 500 req/day | US Equities, ETFs | US | Yes | 4 |
| | [Finnhub](https://finnhub.io) | 60 req/min | Equities, News | US/EU/Asia | Yes | 5 |
| | [Alpha Vantage](https://alphavantage.co) | 25 req/day | Equities, FX, Crypto | Global | Yes | 6 |
| | [EODHD](https://eodhd.com) | 20 req/day | 60+ Exchanges | Global | Yes | 7 |
| **India** | [nsepython](https://github.com/aero31aero/nsepython) | Unlimited | Equities, F&O | India | No | 1 |
| | [jugaad-data](https://github.com/godly-devils/jugaad-data) | Unlimited | Equities, Bhavcopy | India | No | 2 |
| **China** | [akshare](https://github.com/akfamily/akshare) | Unlimited | Equities, Futures | China | No | 1 |
| | [Tushare](https://tushare.pro) | Free tier token | Equities, Macro | China | Yes | 2 |
| **Macro / Commo** | [FRED](https://fred.stlouisfed.org) | Unlimited | Macro, Rates | US/Global | Yes | 1 |
| | [EIA](https://eia.gov/opendata) | Unlimited | Energy | US/Global | Yes | 1 |
| | [World Bank](https://data.worldbank.org) | Unlimited | Macro | Global | No | 2 |
| | [IMF](https://data.imf.org) | Unlimited | Macro | Global | No | 3 |
| **Reference** | [OpenFIGI](https://openfigi.com) | Unlimited | Ticker/ISIN map | Global | No | 1 |
| | [GLEIF](https://lei.gleif.org) | Unlimited | Entity ID | Global | No | 1 |

## Fallback Strategy
1. **Primary:** `yfinance` (widest breadth, no key).
2. **EOD Backup:** `Stooq` (reliable, no key).
3. **Fundamental Backup:** `Alpha Vantage` or `FMP` (if configured).
4. **Macro Backup:** `FRED` (reliable, high coverage).

## Integration Notes
- All providers above should be wrapped using the `BaseProvider` class in `data/provider_base.py`.
- Store API keys in `.streamlit/secrets.toml`.
- Use the `two-tier cache` in `data/cache.py` to stay within free-tier rate limits.
- Always check the `capabilities` matrix in `config/providers.yaml` before routing requests.
