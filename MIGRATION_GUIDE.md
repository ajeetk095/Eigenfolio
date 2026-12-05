# Migration Notes & Rollback Plan (Deliverable 12)

## Migration Strategy
The redesign is **100% additive**. Existing files, imports, and functionality are preserved. New features are gated behind feature flags.

### 1. Enable new features
To enable the new Live Simulation page and button kit, set the following environment variables or add them to `.streamlit/secrets.toml`:
- `FF_NEW_UNIVERSE=true`
- `FF_BUTTON_KIT=true`
- `FF_TEST_DATA_MODE=true` (for offline testing)

### 2. Dependency check
Ensure the following packages are installed:
- `pandas`
- `pyarrow` or `fastparquet` (for Parquet cache)
- `yfinance`
- `streamlit-extras` (optional, for celebration)

### 3. File mapping (New vs Old)
| Feature | Legacy File (preserved) | New File |
| :--- | :--- | :--- |
| Universe | `src/data/universe.py` | `config/universe.py` |
| Loader | `src/data/loader.py` | `data/providers/yfinance_provider.py` |
| Page | `views/live_simulation.py` | `views/live_simulation_v2.py` |
| State | `src/ui/state.py` | `state/store.py` |

## Rollback Plan
If any issues arise, simply unset the feature flags or set them to `false`.

```bash
export FF_NEW_UNIVERSE=false
export FF_BUTTON_KIT=false
```

The app will immediately fall back to the legacy code paths:
- `views/live_simulation_v2.py` imports everything from `views/live_simulation.py` when the flag is off.
- Legacy `MARKETS` dict in `config/universe.py` provides compatibility for old imports.

## Verification Steps
1. Start Streamlit: `streamlit run app.py`
2. Navigate to "Live Simulation".
3. Check for "Redesigned" title (if flag on).
4. Verify "TEST DATA" mode works without network.
5. Toggle "Live" and verify provider fetch (requires internet).
6. Run a simulation and check for "Celebration" 🎉.
