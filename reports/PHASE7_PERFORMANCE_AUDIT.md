# Phase 7 — Performance & Profiling Audit

**Date:** 2026-04-20
**Scope:** data loading, caching, simulation engine, page rendering, memory.

## 1. Data Loading

- `src/data/loader.py` uses an in-process `_CACHE` dict with 2-hour TTL. Good for single-process Streamlit.
- `fetch_price_history_partial` chunks universes into 40-symbol batches and caches each chunk independently → good for large universes and partial retry.
- `_download_history` retries missing tickers individually with a `retry_limit` bound → prevents runaway requests but can still issue many sequential calls for 100-symbol universes.
- No async/parallel download beyond yfinance's `threads=False` (disabled). For 48-venue universes this can be slow on cold cache.

## 2. Caching

- Two cache layers exist but are **disconnected**: `src/data/loader._CACHE` (dict, 2h TTL) vs `data/cache.py` L1/L2 (Parquet snapshots). The redesigned provider path uses `data/cache.py`; the legacy path uses `_CACHE`. No shared invalidation → risk of stale data when switching modes.
- `st.cache_resource` wraps `build_full_result` in `src/ui/cache.py` → model recomputation cached across reruns. Good, but `force_refresh` invalidates the whole result, not just price history.
- No cache size bound / eviction → memory growth in long-running sessions (unbounded `_CACHE` and `_L1`).

## 3. Simulation Engine

- `run_backtest` operates on full price frame; walk-forward loops over rebalance dates. For 100 symbols × 5 years × monthly rebalance this is acceptable but not profiled.
- Ledoit-Wolf shrinkage and K-Medoids clustering are O(n²)–O(n³) in assets; fine for ≤100 assets.
- Monte Carlo bootstrap resamples 500 paths × 63 steps in pure Python loops → likely the hottest path; vectorization candidate.
- No progress callback in `run_backtest` (only `fetch_price_history_partial` has one) → UI appears frozen during long runs.

## 4. Page Rendering

- `test_all_pages.py` confirms all pages render; no timing assertions.
- `build_full_result` is synchronous on the main thread → blocks UI. Consider `st.spinner` (already present via cache_resource) plus background execution for >5s runs.
- No loading skeleton / placeholder widgets → perceived latency high.

## 5. Memory

- Price frames held in both `_CACHE` and session_state copies → duplication.
- Parquet snapshots in `data/snapshots/` grow unbounded; no GC/retention policy.

## 6. Recommendations

1. Unify cache layers: route legacy loader through `data/cache.py` or add a shared invalidation hook.
2. Add bounded LRU eviction (max entries or max bytes) to both `_CACHE` and `_L1`.
3. Vectorize Monte Carlo bootstrap inner loop.
4. Add a progress callback to `run_backtest` and surface via `st.progress`.
5. Profile with `cProfile` on a 100-symbol × 5-year run; record p50/p95 in `reports/PERF_BASELINE.md`.
6. Add retention policy (e.g., 7-day) for `data/snapshots/`.

## 7. Phase 7 Verdict

Performance is adequate for the default synthetic/test-data workflow. Main risks are (a) unbounded cache memory, (b) disconnected cache layers causing staleness, (c) Monte Carlo as the likely hot path, (d) no progress feedback during long runs. None are blockers for correctness; all are improvement candidates.

**Next:** await approval "8" for Phase 8 (Security Deep-Dive).