# 📈 Quant Portfolio Intelligence

**Machine Learning | Quantitative Portfolio Optimization | Investment Risk Analytics**

An interactive, deployable portfolio-management platform built directly on the completed
**MScFE 652 Portfolio Management — Group Work Project 3** research model
(WorldQuant University, individual submission, February 2026).

> **Understand Markets. Optimize Portfolios. Manage Risk.**

The academic model is preserved exactly — nothing replaced, nothing invented:

| Original GWP3 component | Status in this app |
|---|---|
| 12 large-cap U.S. equities (AAPL, MSFT, GOOGL, AMZN, NVDA, META, TSLA, AVGO, COST, ASML, PEP, NFLX) | ✅ identical tickers, identical column order |
| Training Jan 1 2024 – Jun 30 2025 · OOS test Jul 1–31 2025 | ✅ Environment A preserved |
| Baseline max-Sharpe MVO, long-only, 15% cap (PyPortfolioOpt) | ✅ same objective, bounds `(0, 0.15)` |
| Ledoit-Wolf denoising (α* ≈ 0.0442; cond. 55.8 → 39.5) | ✅ reproduced live |
| K-Medoids clustering (K = 4, correlation distance, seed 42) | ✅ same pure-NumPy implementation |
| Combination pipeline: Denoise → Cluster → MVO | ✅ same 4-step construction |
| Rolling walk-forward backtest (W = 126, S = 21) | ✅ training data only |
| Metric conventions (252-day annualisation, rf = 5.25%) | ✅ identical formulas |

The submitted report's published figures (Sharpe 1.572 train / 0.582 OOS, Combo OOS
−7.29% annualised with the best tail risk, etc.) are clearly labelled as static
report references and are never mixed with freshly computed values.

---

## Features

- **Live Simulation (new)** — pick a market (NASDAQ top 100, NSE top 100 / NIFTY 100, or both),
  a time range (1 month to 5 years, year-to-date or custom dates), a universe (top-N, sectors,
  exclusions) and a strategy (equal weight, inverse volatility, minimum variance, maximum Sharpe,
  K-Medoids cluster risk parity, momentum). The walk-forward engine rebalances on a schedule with
  no look-ahead, charges transaction costs, and reports performance vs a benchmark, drawdowns,
  allocation, turnover, a Monte Carlo projection and a ZIP export. A live quote board shows
  gainers/decliners with optional auto-refresh.
- **Navigation-only sidebar** — pages are grouped (Overview, Simulation, Portfolio, Analytics,
  Reports, More); every filter lives on the page it affects.
- **Overview dashboard** — hero, key numbers, feature shortcuts, recent activity, insights.
- **Research pages** — Market Dashboard, Portfolio Optimization, Denoising & Clustering,
  Backtesting, Risk Analytics, Investment Insights, Methodology.
- **Design system** — one token stylesheet (`src/ui/theme.py`), colour-blind-safe chart palette,
  keyboard focus styles, skip link, reduced-motion support, data-table alternatives for charts.
- **Honest data handling** — Yahoo Finance via `yfinance` (delayed, not tick data), chunked and
  failure-tolerant downloads, freshness timestamps; nothing is invented when the provider fails.
- **Tests** — pytest covering financial maths, the simulation engine (constraints, no look-ahead,
  costs), universes, validation and AppTest smoke tests of the pages (offline, synthetic data).

### Important caveats

- The universe lists in `data/universes/` are **snapshots** (see `meta.json` for date and sources).
  Index membership changes; refresh the CSVs when needed (`scripts/update_universes.py`).
- Simulations apply **today's constituents to the past** (survivorship bias) and flatter results.
- "Both markets" mixes USD and INR prices without FX conversion; treat it as exploratory.
- Default risk-free rates (US 4.0%, India 6.5%) are editable assumptions.
- Educational tool, not investment advice.

## Technology stack

Developed and tested with Streamlit 1.68 and Python 3.13 (requirements floor: Streamlit 1.50).

Python 3.10–3.12 · Streamlit · pandas/numpy/scipy · scikit-learn (LedoitWolf)
· PyPortfolioOpt (EfficientFrontier) · yfinance · Plotly · pytest

## Repository structure

```text
app.py                  # entrypoint: theme, st.navigation, header, footer
views/                  # one script per page (home, live_simulation, ...)
src/
  config.py             # model parameters
  security.py           # input validation, safe errors
  data/                 # loader (yfinance), validation, universe (NASDAQ / NSE lists)
  models/               # optimisation, denoising, clustering, backtesting, risk, pipeline
  simulation/           # config models, strategies, engine, validation, ranges, Monte Carlo, service
  ui/                   # theme, layout (header/footer), navigation, components, charts, state
data/universes/         # nasdaq_top100.csv, nse_top100.csv, meta.json
scripts/                # update_universes.py
tests/                  # financial, simulation and app smoke tests
assets/ notebooks/ reports/ research/
```

Adding a page: create `views/<name>.py` and add one `PageSpec` in `src/ui/navigation.py`.

## Quick start (local)

```bash
# 1. clone
git clone https://github.com/ajeetk095/GWP3-Quant-Portfolio-Intelligence.git
cd GWP3-Quant-Portfolio-Intelligence

# 2. create an environment (recommended)
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. install pinned dependencies
pip install -r requirements.txt

# 4. run the financial tests (optional but recommended)
python -m pytest tests/ -v

# 5. launch
streamlit run app.py
```

The app opens on the Home page. The full model runs on first load (downloads
Jan 2024 → Jul 2025 daily data for 12 tickers, ~5–20 s) and is then cached.

## Configuration

- **No API key is required** — prices, FX and company lists come from Yahoo Finance.
- Optional keys go in Streamlit secrets (`.streamlit/secrets.toml` locally, *App settings → Secrets*
  on Streamlit Cloud); copy `.streamlit/secrets.toml.example`. Never commit real keys. Only *whether*
  a key is configured is ever shown (Settings → Data providers), with a **Test** button per provider.
- Theme/XSRF settings: `.streamlit/config.toml`.
- All model parameters live in `src/config.py`; the academic values must not be changed if you need
  to reproduce the GWP3 results.

## Data modes (every page)

| Mode | What it shows |
|---|---|
| **Tested** (default) | Reproducible reference run: fixed assignment windows, bundled company snapshots, a simulation window ending 31 Jul 2025. If the provider is down the published (static, labelled) figures are shown. |
| **Live** | Same methods on the latest data: latest 373-day train / 21-day test windows, live company lists, window ending today. |
| **Both** | Tested and live side by side (comparison table + a View switch). |
| **Demo** (Live Simulation toggle) | Offline synthetic data, always labelled “not market prices”. |

Each page has a toolbar: **Refresh** (re-render from cache), **Sync** (bypass caches), **Reset**
(controls to initial values), **Clear** (remove results), **Defaults** (apply Settings defaults) — enabled
where they make sense. Celebrations (balloons) can be switched on in Settings.

## Live Simulation: 48 exchanges / venues

Pick **region → country → market → sector → company** and a time range; the engine converts every
price series to one **base currency** at daily FX rates (sub-unit quotes such as London pence are scaled),
then runs the walk-forward simulation (no look-ahead, costs on traded notional) with a benchmark converted
the same way. After a run, Home, Risk Analytics and Insights show the latest result.

Coverage is **honest, not uniform**:

- *Full / partial* — equity listings via Yahoo's exchange screener (all companies, paged), cached 24 h.
  Fallback chain: live → cache → stale cache → bundled reference snapshot.
- *No free source* (ADX, DFM, BVL, HOSE, NGX, Casablanca, KASE, MCX, DCE, ZCE, SHFE/INE) — use
  **Custom prices** (CSV upload) in the Simulation tab.
- Futures (CME, ICE) are bundled as continuous-contract proxies from Yahoo.
- The bundled universes are **snapshots** — verify before relying on them (`scripts/update_universes.py`).
- At most **300 instruments** per run.

## Data sources & API keys

| Source | Key? | Use | Limits (free tier — verify on your dashboard) |
|---|---|---|---|
| Yahoo Finance (yfinance) | none | prices, FX, quotes, company lists | unofficial, delayed, may rate-limit |
| FRED | `FRED_API_KEY` | risk-free rates, FX fallback | generous |
| EIA | `EIA_API_KEY` | WTI / Brent spot (macro panel) | generous |
| OilPriceAPI | `OILPRICEAPI_API_KEY` | latest oil/gas (macro panel) | ≈50 requests/day |
| Polygon | `POLYGON_API_KEY` | US gap-fill (≤8 symbols per run) | ≈5 requests/minute |
| FMP | `FMP_API_KEY` | US gap-fill (≤8 symbols per run) | no bulk/list endpoints on free |
| Alpha Vantage | `ALPHAVANTAGE_API_KEY` | US gap-fill (≤8 symbols per run) | ≈25 requests/day |
| Twelve Data (optional) | `TWELVEDATA_API_KEY` | *recommended extra free key* for broader non-US gap-filling; not wired yet | 800 requests/day, 8/min |

The keyed providers cannot supply whole universes on free plans; they are context sources and tiny gap-fillers.
Endpoint shapes for EIA, Polygon, FMP and OilPriceAPI were written from documentation and have only been
tested against mocks — use Settings → **Test** after adding a key.

No market observation is ever fabricated: if a source fails, the app says so and shows nothing invented.

## Testing

```bash
python -m pytest tests/ -v        # financial maths, simulation engine, every page (offline, synthetic data)
pip-audit -r requirements.txt     # dependency vulnerabilities
bandit -r src/ app.py views/      # static security scan
```

## Deployment

See **[reports/DEPLOYMENT_GUIDE.md](reports/DEPLOYMENT_GUIDE.md)** — a
beginner-friendly, step-by-step guide to GitHub + Streamlit Community Cloud
(free, no local server needed).

## Troubleshooting

| Symptom | Fix |
|---|---|
| "Market data could not be loaded" | Yahoo Finance temporarily unreachable — press 🔄 Refresh; check your connection. |
| `PyPortfolioOpt` install error | Ensure Python 3.10–3.12; the app falls back to a SciPy solver with identical constraints if the import fails. |
| Slow first load | First run downloads 18 months of daily data for 12 tickers; afterwards cached ~1 h. |
| Numbers differ slightly from the report | Expected — the report used data downloaded Jan–Jul 2025; the app recomputes with current data and always discloses which is which. |

## Disclaimer

This platform is an educational and quantitative research tool. Outputs are
estimates subject to data limitations and model assumptions — not guaranteed
returns and not personalized financial advice. See the in-app disclaimer.

## Developer

**Ajeet** — *Bridging code & capital.*
GitHub: <https://github.com/ajeetk095> ·
LinkedIn: <https://www.linkedin.com/in/ajeek095/> ·
Email: ajeetk095@gmail.com


## Methodology notes (2.2.0)
- Metrics follow standard definitions (see `src/models/risk_metrics.py`). The submitted GWP3 report used notebook conventions for Sortino and CVaR; both are still reported, labelled `(notebook)`, for comparison.
- The out-of-sample window is ~21 trading days, so rankings between models are **not statistically significant**; the app shows bootstrap confidence intervals to make this visible.
- Live data only: no synthetic prices are used anywhere in the app. See `CHANGELOG.md` for limitations.
- Development: `pip install -r requirements-dev.txt`, `ruff check .`, `pytest`. Container: `docker build -t eigenfolio . && docker run -p 8501:8501 eigenfolio`.
