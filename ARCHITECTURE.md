# Architecture — Eigenfolio Live Simulation Redesign (Deliverable 2)

## 1. High-level architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                        Streamlit App (app.py)                      │
│  st.navigation → pages/*  (UI only, thin)                          │
└──────────────┬─────────────────────────────────────────────────────┘
               │
   ┌───────────┴───────────┐
   │   UI Layer            │  views/*, src/ui/*
   │  components, buttons, │  (forms, fragments, charts)
   │  filters, provenance  │
   └───────────┬───────────┘
               │ reads/writes
   ┌───────────┴───────────┐
   │   State Layer         │  state/store.py, state/propagation.py
   │  single source of     │  (simulation_results, selected_filters,
   │  truth in session_state│   last_run_ts, data_mode, cache_version)
   └───────────┬───────────┘
               │
   ┌───────────┴───────────┐       ┌────────────────────────────┐
   │   Simulation Layer    │       │   Data Layer               │
   │  sim/model_adapter.py │◄─────►│  data/provider_base.py     │
   │  sim/engines/*        │       │  data/providers/*.py       │
   │  sim/registry.py      │       │  data/cache.py             │
   │  reproducibility.py   │       │  data/normalize.py         │
   └───────────┬───────────┘       │  data/validate.py          │
               │                   └────────────┬───────────────┘
               │                                │
   ┌───────────┴───────────┐       ┌────────────┴───────────────┐
   │   Config Layer        │       │   External Providers       │
   │  config/universe.py   │       │  yfinance, stooq, FRED,   │
   │  (48 venues, GICS-11) │       │  EIA, AV, FMP, Polygon,   │
   │  config/providers.yaml│       │  NSE/BSE, akshare, ...     │
   └───────────────────────┘       └────────────────────────────┘
```

## 2. Data flow (request → result)

```
User selects Market→Country→Sector→Company→Range→Model/Params
        │
        ▼
UI (st.form) validates inputs → validate_config()
        │
        ▼
Data Layer: provider.get_ohlcv(scope, range)
   ├── cache lookup (in-memory → on-disk Parquet snapshot)
   ├── if miss: provider fetch with retries/backoff/circuit breaker
   ├── normalize (suffix, FX, corporate actions)
   └── validate (schema/dtype/monotonic/gap/outlier → quarantine)
        │
        ▼
Simulation Layer: model_adapter.auto_detect() → wrap existing model
   ├── fit(data_train, params)   [train/test split by timestamp]
   ├── predict(fitted, horizon)  [paths]
   └── reproducibility: seed + snapshot hash + model version
        │
        ▼
engines/* run selected simulation type
   (deterministic replay / MC GBM-bootstrap-block-bootstrap /
    factor-regression / scenario shocks)
        │
        ▼
Result object + metrics + propagation publish
        │
        ▼
state/store: simulation_results = result
state/propagation: invalidate dependents → re-render
        │
        ▼
All downstream pages/widgets recompute; provenance badges shown
```

## 3. State / propagation diagram

```
┌──────────────────────────────┐
│  Central State Store         │  (single source of truth)
│  st.session_state keys:      │
│   - simulation_results       │
│   - selected_filters         │
│   - last_run_ts              │
│   - data_mode (test|live)    │
│   - cache_version            │
│   - feature_flags            │
└──────────────┬───────────────┘
               │ publish(result, filters, ts, mode, version)
               ▼
┌──────────────────────────────┐
│  Dependency Registry         │
│  key → set of (page, widget) │
│  e.g. simulation_results →   │
│   [market_dashboard.kpis,    │
│    portfolio_optimization,   │
│    risk_analytics, ...]      │
└──────────────┬───────────────┘
               │ invalidate dependents
               ▼
┌──────────────────────────────┐
│  Re-render only dependents   │  (st.fragment / rerun scoped)
│  + propagation log (debug)   │
└──────────────────────────────┘
```

Flow on simulation completion:
1. `store.publish(simulation_results=result, selected_filters=..., last_run_ts=now, ...)`
2. `propagation.invalidate(keys=['simulation_results'])` → marks dependents stale.
3. Each dependent page checks `store.is_stale(page)` on render → recomputes.
4. Propagation log panel lists: "Updated: market_dashboard.kpis, portfolio_optimization.allocations, risk_analytics.var, …"

## 4. Caching tiers

```
L1: st.cache_data(ttl=..., key=(mode, scope, range, version))
L2: on-disk Parquet snapshot store (immutable, content-hashed)
     referenced by simulation runs for reproducibility
```

## 5. Button kit (shared, semantic)

Refresh | Reset | Clear | Default | Sync | Live/Test toggle | Simulate/Run | Re-run | Pause/Resume | Export | Save/Load Scenario | Compare Runs | Celebration 🎉
- Disabled when preconditions unmet; tooltips always shown.
- Celebration fires once per successful run (st.balloons / st_confetti), toggleable, non-blocking.

## 6. Data mode

- Default: TEST DATA (deterministic synthetic, seeded, labelled "TEST DATA — not live").
- Toggle: LIVE DATA (pulls from configured APIs).
- Tabs/side-by-side: "Model-tested results" vs "Live/latest results" + delta column.
- Provenance badge on every table/chart: source, fetch timestamp, TTL, stale warning.

## 7. Security / secrets

- Read only from st.secrets; never log/display keys.
- Graceful degrade if key missing → show which feature is off.
- No blocking network calls on page load in test mode.

## 8. Feature flags (default safe)

FF_NEW_UNIVERSE, FF_PROVIDER_ABSTRACTION, FF_TEST_DATA_MODE (default true), FF_PROPAGATION, FF_BUTTON_KIT, FF_MODEL_ADAPTER.
Old paths remain as fallback wrappers.

## Approval requested
Proceed to Deliverable 3 (config/universe.py + providers.yaml, all 48 venues)? 
```

Awaiting approval.<|end|><|start|>Write to=assistant<|channel|>analysis<|message|>File created successfully at: C:\Users\Ajeet Kumar\Downloads\Eigenfolio\ARCHITECTURE.md (file state is current in your context — no need to Read it back)<|end|><|start|>Assistant to=bash<|channel|>analysis <|constrain|>xml<|message|><rfl:parameter name="command">
echo done
---

## Implementation Status (added 2026-04-20 audit)

Modules documented above that are **planned but not yet implemented** in this
branch:

- `sim/model_adapter.py`
- `sim/engines/*`
- `sim/registry.py`
- `reproducibility.py`
- `state/propagation.py`

Present and working today:

- `state/store.py` (central state store)
- `data/provider_base.py`, `data/providers/yfinance_provider.py`
- `data/cache.py`, `data/normalize.py`, `data/validate.py`
- `config/universe.py` (48 venues), `config/providers.yaml`
- `ui/buttons.py` (standardized button kit)
- `views/live_simulation_v2.py` (feature-flagged)

The live simulation engine currently lives in `src/simulation/*` and
`src/models/*`; the `sim/*` layer is a future refactor target and is **not**
required for the app to run.
