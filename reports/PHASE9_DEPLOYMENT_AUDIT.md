# Phase 9 — Deployment & Packaging Audit

**Date:** 2026-04-20
**Scope:** deployment readiness, packaging, environment reproducibility.

## 1. Deployment Configuration

- `.streamlit/config.toml` present: theme, XSRF on, upload cap 5MB, usage stats off. Good.
- `app.py` is the entrypoint (used by Streamlit Cloud and tests). Good.
- `requirements.txt` pins upper bounds on all runtime deps. Good.
- **Gap:** no `runtime.txt` / Python version pin for Streamlit Cloud. Recommend `python-3.11` or `3.12` (3.14 wheels incomplete).
- **Gap:** no CI workflow (`.github/workflows/`) for tests/lint/audit. Recommend adding.

## 2. Packaging (Eigenfolio_Production_Ready.zip)

- No build script present to produce the zip. Recommend `scripts/package.py` that zips source + excludes `__pycache__`, `.git`, secrets, snapshots.
- `reports/` includes large PDFs (`GWP3_Project_Explanation.pdf`, `GWP3_Technical_Report.pdf`) which bloat the package; consider excluding or compressing.

## 3. Environment Reproducibility

- No lock file (`requirements.lock` / `poetry.lock`). Recommend `pip-compile` or `uv lock`.
- `streamlit-extras` is an optional import (celebration) but not in requirements → graceful degrade must be verified (currently untested).
- `data/snapshots/` is created at import time in `data/cache.py` (`SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)`) → directory creation side-effect on import. Minor; recommend lazy creation.

## 4. .gitignore Coverage

- Missing `data/snapshots/` (Parquet cache) and `state/` runtime artifacts. Add.
- Missing `*.lock` / build artifacts. Minor.

## 5. Recommendations

1. Add `runtime.txt` with `python-3.11`.
2. Add `.github/workflows/ci.yml` running pytest + pip-audit + bandit.
3. Add `scripts/package.py` for reproducible zip.
4. Add lock file via `pip-compile`.
5. Add `data/snapshots/` and `*.lock`? (no) to `.gitignore`.
6. Verify `streamlit-extras` graceful degrade with a test.

## 6. Phase 9 Verdict

Deployment documentation is thorough (DEPLOYMENT_GUIDE.md). Packaging/CI/reproducibility gaps remain: no lock file, no CI workflow, no runtime pin, no package script, unverified optional-dependency degrade. These are pre-production polish items, not blockers.

**Next:** await approval "10" for Phase 10 (Documentation Audit).