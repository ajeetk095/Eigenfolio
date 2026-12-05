# Phase 6 — Testing, Validation & Coverage Audit

**Date:** 2026-04-20
**Scope:** all test files under `tests/`, synthetic data generator, coverage gaps, edge cases.
**Environment note:** runtime dependencies (pandas, streamlit, pytest, yfinance, pyarrow/fastparquet) are **not installed** in the active Python 3.14 interpreter, so the suite could not be executed here. Findings are based on static review only. Installing the deps is required before any test result can be claimed.

## 1. Test Inventory

| File | Lines | Scope |
|---|---|---|
| `tests/test_all.py` | 171 | Financial correctness: weights, metrics, denoising, clustering, optimization |
| `tests/test_simulation.py` | 92 | Engine, universe, validation, ranges, Monte Carlo |
| `tests/test_all_pages.py` | 72 | Every Streamlit page renders with data and with provider failure |
| `tests/test_app_smoke.py` | 136 | App-level smoke tests |
| `tests/test_data_loader.py` | 27 | `_extract_close` multi-index parsing |
| `tests/test_contact.py` | 59 | Contact form validation + Gmail SMTP |
| `tests/test_redesign.py` | 33 | New 48-venue universe + normalization |
| `tests/synthetic.py` | 22 | Deterministic synthetic price generator |

Total: 8 test files, ~612 lines.

## 2. Synthetic Data Integrity

- `synthetic_prices` generates deterministic GBM-style paths keyed by ticker; used by both `test_simulation.py` and `test_all_pages.py`.
- `test_simulation._setup` slices `px.index[300]` as start and uses 800 periods → leaves ~500 trading days, enough for walk-forward with monthly rebalance.
- **Risk:** synthetic data is too well-behaved (low volatility, no gaps, no missing tickers). Engine's gap-handling and quarantine paths in `data/validate.py` are not exercised by any test.
- **Risk:** no test asserts determinism of `synthetic_prices` across runs (seed stability). A silent change to the generator would invalidate all downstream assertions.

## 3. Coverage Gaps (modules with NO tests)

| Module | Why it matters | Gap |
|---|---|---|
| `config/universe.py` | 48-venue canonical config, helpers | Only `test_redesign.py` checks count + `get_venue(3)`. Missing: region grouping, country filter, suffix coverage, LEGACY_MARKETS shim. |
| `data/normalize.py` | 24-suffix map, FX conversion | Only `split_suffix` and `normalize_ticker` tested. Missing: `country_for`, `currency_for`, `fx_convert`. |
| `data/validate.py` | OHLCV quarantine | **No tests at all.** Outlier z-score, monotonic sort, all-NaN drop, empty input untested. |
| `data/cache.py` | L1/L2 two-tier cache | **No tests.** TTL expiry, L2 parquet round-trip, `cache_clear`, `snapshot_hash` untested. |
| `data/providers/yfinance_provider.py` | Provider adapter | **No tests.** Import path was fixed; no regression test guards it. |
| `ui/buttons.py` | Standardized button kit | **No tests.** |
| `state/store.py` | Central state store | **No tests.** |
| `src/simulation/ranges.py` | Date range resolver | Only `resolve_range('1 year', ...)` tested. |
| `src/simulation/service.py` | Pipeline orchestration | **No tests.** |
| `src/models/pipeline.py` | Academic GWP3 pipeline | Exercised only indirectly via page smoke tests. |
| `src/security.py` | Input validation | **No direct tests.** |

## 4. Edge Cases in Walk-Forward Engine

- `test_no_lookahead` mutates future prices and asserts weights unchanged up to `cut`. Good, but only checks `min_variance`; other 6 strategies untested for lookahead.
- `test_costs_reduce_return` compares 0 vs 100 bps. Good.
- **Missing:** empty/NaN price frames, single-asset universe, all-zero returns, rebalance date on a market holiday, survivorship (delisted ticker) handling, transaction cost rounding.
- **Missing:** `has_errors` / `validate_config` only tested for inverted dates; missing range-too-short, too-few-symbols, future end date beyond `date.today()`.

## 5. Monte Carlo

- `test_montecarlo_shapes_and_seed` checks determinism for bootstrap and non-None for Normal/Student-t. 
- **Missing:** output shape (n_paths × horizon), NaN handling, invalid method string, seed reproducibility across methods, percentile monotonicity.

## 6. Page Smoke Tests

- `test_all_pages.py` is strong: parametrizes all pages × {data, failing provider}. Good coverage of crash-resistance.
- **Gap:** does not verify that the redesigned `views/live_simulation_v2.py` path is actually exercised when `FF_NEW_UNIVERSE=true`. The flag defaults off, so the v2 page is untested in CI.
- **Gap:** no assertion on empty-state UI (e.g., "No data available" message) rendering.

## 7. Recommendations

1. Install dependencies (`pip install -r requirements.txt`) in a venv with Python 3.11/3.12 (3.14 wheels may be incomplete) and run `pytest -q` to establish a baseline; record results in `reports/TEST_BASELINE.md`.
2. Add unit tests for `data/validate.py`, `data/cache.py`, `data/normalize.py` (country_for, currency_for, fx_convert), `config/universe.py` helpers.
3. Add a regression test importing `data.providers.yfinance_provider` to guard the fixed import.
4. Set `FF_NEW_UNIVERSE=true` in the page smoke test matrix to cover the v2 page.
5. Add property-based tests (hypothesis) for weight constraints and Monte Carlo percentile monotonicity.
6. Add a determinism test for `synthetic_prices`.

## 8. Phase 6 Verdict

Testing infrastructure exists and is reasonably structured, but **coverage is concentrated in financial math and page rendering**; the new redesign modules (cache, validation, normalization, provider adapter, state store, button kit) have **essentially no direct tests**. Before claiming production readiness, the gaps in §3 must be closed and the suite must actually run green in a properly provisioned environment.

**Next:** await approval "7" for Phase 7 (Performance & Profiling).