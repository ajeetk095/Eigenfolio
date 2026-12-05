# Eigenfolio — Quant Portfolio Intelligence (GWP3)

A Streamlit-based quantitative portfolio research application with a walk-forward
simulation engine, risk analytics, and an optional live-market data mode. Runs
fully offline in **Test Data** mode (deterministic synthetic prices) by default.

## Features

- **Walk-forward simulation** — no look-ahead bias; transaction costs applied;
  monthly rebalance with survivorship-bias flagging.
- **Strategies** — minimum variance, maximum Sharpe, momentum, risk parity,
  cluster risk parity, equal weight, inverse volatility.
- **Risk analytics** — Sharpe, Sortino, max drawdown, CVaR/ES, Calmar, risk
  contributions, HHI / effective N.
- **Covariance & clustering** — Ledoit-Wolf shrinkage, K-Medoids on
  correlation distance.
- **Monte Carlo projection** — bootstrap / normal / Student-t.
- **48-venue global universe** — grouped by region, GICS-11 sector taxonomy,
  cascading Market → Country → Sector → Company selectors.
- **Provider abstraction** — yfinance adapter behind a common interface, with
  graceful degrade when a key is missing.
- **Two-tier cache** — in-memory L1 + on-disk Parquet L2 snapshots with
  content hashing for reproducibility.
- **Ticker normalization** — 24 international suffixes, currency mapping, FX
  conversion.
- **Standardized button kit** — Refresh, Reset, Clear, Default, Sync, Live/Test
  toggle, Simulate/Run, Re-run, Pause/Resume, Export, Save/Load scenario,
  Compare runs, Celebration.
- **Central state store** — shared session state across pages.
- **Feature flags** — `FF_NEW_UNIVERSE`, `FF_PROVIDER_ABSTRACTION`,
  `FF_TEST_DATA_MODE`, `FF_PROPAGATION`, `FF_BUTTON_KIT`, `FF_MODEL_ADAPTER`.

## Quick start

```bash
# 1. Create a virtual environment (Python 3.11 or 3.12 recommended;
#    3.14 wheels may be incomplete)
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app (offline Test Data mode by default)
streamlit run app.py
```

Open http://localhost:8501. Toggle **Live / Test** to fetch real market data
(requires internet; yfinance, no API key).

## Tests

```bash
pytest -q
```

The suite uses synthetic data only — no network access required. Tests live in
`tests/` (financial correctness, page smoke tests, data loader, contact form,
redesign modules).

## Configuration

Feature flags are read from environment variables (default shown):

| Flag | Default | Effect |
|---|---|---|
| `FF_NEW_UNIVERSE` | `false` | Enable the redesigned 48-venue Live Simulation page |
| `FF_BUTTON_KIT` | `true` | Use the standardized button kit |
| `FF_TEST_DATA_MODE` | `true` | Offline deterministic data (no network) |
| `FF_PROVIDER_ABSTRACTION` | `false` | Route through the new provider layer |
| `FF_PROPAGATION` | `false` | Cross-page state propagation |
| `FF_MODEL_ADAPTER` | `false` | Model adapter interface |

## Secrets

Credentials are read **only** from `st.secrets` or environment variables. Never
commit real credentials or a populated `secrets.toml`.

- Gmail contact form: copy `.streamlit/secrets.example.toml` to
  `.streamlit/secrets.toml` and fill in a Google **App Password** (not your
  regular Gmail password). Alternatively set `GMAIL_EMAIL` and
  `GMAIL_APP_PASSWORD` environment variables.

## Security

See `SECURITY.md`. Summary: strict input validation (tickers, dates), XSRF
protection enabled, 5 MB upload cap, generic error messages, no eval/exec/shell,
no pickle deserialization, no user-uploaded code paths.

## Project layout

```
app.py                 # Streamlit entrypoint
config/                # 48-venue universe, provider capability matrix
data/                  # provider base, adapters, cache, normalize, validate
src/                   # simulation engine, models, data loader, UI, security
state/                 # central state store
ui/                    # button kit
views/                 # pages (incl. live_simulation_v2 under feature flag)
tests/                 # pytest suite (synthetic data only)
reports/               # audits, deployment guide, technical report
```

## License

See `LICENSE`.