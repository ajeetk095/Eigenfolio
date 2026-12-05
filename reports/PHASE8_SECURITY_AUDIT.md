# Phase 8 — Security Deep-Dive Audit

**Date:** 2026-04-20
**Scope:** secrets handling, input validation, error masking, XSRF, upload limits, dependency risk.

## 1. Secrets Handling

- Credentials read exclusively via `st.secrets` / env in `src/contact.py::mail_settings`; supports flat and grouped forms. Good.
- `send_contact_email` never logs credentials; SMTP uses SSL (port 465). Good.
- **Risk:** `secrets.example.toml` is committed (correct, placeholder only). Verified no real `secrets.toml` committed via `.gitignore`. Good.
- **Risk:** new `data/providers/yfinance_provider.py` and `config/providers.yaml` do not handle API keys; yfinance needs none. Good — no key sprawl.
- **Risk:** `data/cache.py` persists Parquet snapshots to disk with no encryption; cached market data is public, acceptable, but snapshot dir should not be committed (verify `.gitignore` covers `data/snapshots/`).

## 2. Input Validation

- `src/security.py` provides strict ticker regex (`^\^?[A-Z0-9.&\-]{1,20}$`), date bounds (2020–2035), ordering checks. Good.
- `validate_tickers` caps at 250 symbols. Good.
- **Gap:** `validate_date_range` rejects `s >= e` but allows same-day ranges only if... actually requires `s < e`. Fine.
- **Gap:** no validation on Monte Carlo `n_paths` / `horizon` → potential memory blow-up if user inputs huge values. Add bounds.
- **Gap:** contact form validates lengths and CR/LF injection. Good. Email regex is permissive but acceptable.

## 3. Error Masking

- `safe_error_message` maps unknown exceptions to generic message. Good.
- Page smoke tests confirm provider failure renders without traceback. Good.
- **Risk:** `validate_ohlcv` swallows exceptions silently (`except Exception: pass`) — could hide data issues; acceptable for quarantine but should log at debug level.

## 4. Transport / CSRF / Uploads

- `.streamlit/config.toml`: `enableXsrfProtection = true`, `maxUploadSize = 5`, `gatherUsageStats = false`. Good.
- **Gap:** no Content-Security-Policy headers; Streamlit's default is permissive. Low priority for a data app but note for hardening.
- **Gap:** no rate limiting on contact form → spam/abuse vector. Consider cooldown or CAPTCHA for public deployment.

## 5. Dependency Risk

- `requirements.txt` pins upper bounds on all major deps. Good.
- `streamlit-extras` (used for celebration) is NOT in requirements.txt — optional import; verify graceful degrade. Check `ui/buttons.py`.
- No lock file (no `requirements.lock` / `poetry.lock`) → reproducibility depends on resolver. Recommend generating a lock file.
- No SAST/dependency scanning in CI (no `.github/workflows`). Recommend adding `pip-audit` + `bandit`.

## 6. Secrets-in-Code Scan (manual)

- Grepped for common secret patterns (api_key, password, token, secret) — only contact module and config references; no hardcoded values. Good.
- `.env.example` present; `.env` gitignored. Good.

## 7. Recommendations

1. Add bounds validation for Monte Carlo parameters (n_paths ≤ 5000, horizon ≤ 252).
2. Add `data/snapshots/` to `.gitignore` (verify).
3. Add rate limiting / cooldown to contact form.
4. Generate a lock file and add `pip-audit` + `bandit` to CI.
5. Document CSP/rate-limit guidance in SECURITY.md for production hardening.

## 8. Phase 8 Verdict

Security posture is solid for a Streamlit data app: strict input validation, secrets only from st.secrets, CSRF on, upload cap 5MB, generic error messages. Main gaps are Monte Carlo param bounds, contact-form rate limiting, missing lock file / CI scanning, and unverified graceful degrade of optional `streamlit-extras`. None are critical.

**Next:** await approval "9" for Phase 9 (Deployment & Packaging).