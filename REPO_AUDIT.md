# Repo Audit — Eigenfolio (Deliverable 1)

## Existing File Tree (unchanged)
See README.md / project root. Key modules:
- app.py (entrypoint)
- src/config.py (academic constants, tickers, developer profile)
- src/data/universe.py (US/IN markets, NASDAQ/NSE top-100 CSVs)
- src/data/loader.py (yfinance history + quotes, caching)
- src/data/validation.py
- src/simulation/* (engine, models, montecarlo, ranges, service, strategies, validation)
- src/ui/* (cache, charts, components, formatting, layout, navigation, prefs, simulation_view, state, theme)
- src/models/* (backtesting, clustering, denoising, forecasting, optimization, pipeline, recommendations, risk_metrics)
- views/* (12 pages incl. live_simulation.py)
- tests/* (test_all, test_all_pages, test_app_smoke, test_contact, test_data_loader, test_simulation, synthetic)
- data/universes/* (NASDAQ top100, NSE top100, meta.json)
- research/, reports/, notebooks/, assets/

## What exists today
- Live Simulation page supports only 2 markets (US NASDAQ, IN NSE) with top-100 lists.
- Data provider: yfinance only; in-memory dict cache.
- Simulation: deterministic replay with MC projection; config fingerprinting for reproducibility.
- State: per-page session_state keys (sim_result, focus_symbol, prefs); notifications/activity helpers in src/ui/state.py.
- Buttons: Run simulation, Refresh quotes, download ZIP; no standardized button kit.
- No model adapter interface; simulation service uses hard-coded strategies.
- No test-data synthetic mode; live network required for simulation.
- No propagation registry; downstream pages do not auto-update.

## What will be added (additive only — nothing removed)
New modules (feature-flagged, backward compatible):
- config/universe.py — 48-venue canonical config (exchange_id, name, country, region, timezone, calendar, currency, asset_classes, benchmark, GICS-11 sectors). Re-exports existing MARKETS for compatibility.
- config/providers.yaml — provider capability matrix + fallbacks.
- data/provider_base.py + data/providers/*.py — Provider abstraction (get_ohlcv/get_fundamentals/get_macro/get_commodity), adapters: yfinance, stooq, twelvedata, finnhub, tiingo, eodhd, marketstack, alpha_vantage, fmp, polygon, nsepython, jugaad, bhavcopy, akshare, tushare, jpx/twse/hkex/krx/sgx public, eia, fred, worldbank, imf, oecd, nasdaqdatalink, usda, fao, frankfurter, ecb, bis, sec_edgar, gleif, openfigi, gdelt/newsapi/reddit (optional). Each degrades gracefully if key missing.
- data/cache.py — two-tier (st.cache_data + on-disk Parquet snapshot store) with content hash; immutable snapshots referenced by runs.
- data/normalize.py — ticker suffix handling, ISIN/CUSIP mapping, FX conversion, corporate actions.
- data/validate.py — schema/dtype/monotonic/gap/outlier quarantine (extends existing).
- sim/model_adapter.py — abstract adapter (fit/predict/metadata) + auto-detect wrapper for existing model; do not modify internals.
- sim/engines/* — deterministic replay, Monte Carlo (GBM/bootstrap/block-bootstrap), factor/regression, scenario shocks.
- sim/registry.py — simulation type registry.
- state/store.py — central state store (simulation_results, selected_filters, last_run_ts, data_mode, cache_version).
- state/propagation.py — dependency registry + publish/invalidate/rerender + propagation log.
- pages/live_simulation.py (or views/live_simulation.py rewrite behind feature flag) — new cascading UI; keep old as fallback wrapper.
- ui/components.py additions + ui/buttons.py — standardized button kit (Refresh/Reset/Clear/Default/Sync/Live-Test/Re-run/Export/Compare/Celebration).
- utils/logging.py, utils/errors.py, utils/reproducibility.py.
- tests for normalization, adapters (mocked), propagation, reproducibility, cache invalidation, integration (offline test mode).
- RECOMMENDATIONS.md — free API table.

## Risks & conflicts
1. Universe scale: 48 venues × GICS-11 × companies; company lists must be derived from config, not hard-coded. Existing CSVs only cover 2 markets; new config must keep them as the source for US/IN to avoid breaking tests.
2. Provider rate limits & network: page load must not block on network in test mode; test data default required.
3. Look-ahead bias: existing simulation already uses trailing window ending day before weights take effect; must preserve.
4. Survivorship bias: include delisted where provider supports; document.
5. Reproducibility: seed + data snapshot hash + model version must be stored/displayed; re-run identical.
6. State rerun loops: Streamlit reruns entire script; central store must be idempotent and avoid infinite loops; use fragments.
7. Backward compat: existing tests import src.data.universe, src.simulation.*, src.ui.state; keep all public APIs.
8. Secrets: read only from st.secrets; graceful degrade.
9. Lint/tests must stay green.

## Feature flags (default safe)
- FF_NEW_UNIVERSE (default false until approved)
- FF_PROVIDER_ABSTRACTION
- FF_TEST_DATA_MODE (default true)
- FF_PROPAGATION
- FF_BUTTON_KIT
- FF_MODEL_ADAPTER
Each new behaviour gated; old paths remain as fallback wrappers.

## Approval requested
Proceed with Deliverable 2 (architecture diagram + data-flow + state/propagation diagram) and then code? (User must approve audit first per instructions.)
