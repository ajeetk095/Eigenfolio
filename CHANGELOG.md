# Changelog

## 2.2.1 — contact form
- New **Contact** page (also linked from the footer and About): name, email, subject, message, Send. Sends through your SMTP secrets, sets Reply-To to the visitor, clears every field after a successful send, keeps them if validation fails.
- Protection: header-injection stripping, length limits, honeypot, 30 s per-session cooldown, 20 messages/hour global cap, passwords never shown or logged.

## 2.2.0 — institutional review fixes
**Quant correctness**
- Sortino now uses root-mean-square shortfall below the risk-free rate over all days (was the std of below-target days).
- CVaR 95% is the daily, unscaled expected shortfall; the report's sqrt(252)-scaled figure is kept as `CVaR 95% (notebook, ann.)`, and the old Sortino as `Sortino (notebook)`.
- Portfolio returns are built from simple returns, then logged (weighted sums of log returns biased wealth and drawdown).
- Total-return ETF benchmarks (QQQ, SPY, NIFTYBEES) added; price-index benchmarks now carry an explicit bias note.
- Out-of-sample Sharpe shows block-bootstrap 95% intervals and a deflated Sharpe probability.
- New strategies: Hierarchical Risk Parity, Minimum CVaR, Maximum Diversification.

**Data**
- Synthetic/demo data removed from the UI; the simulator only uses real prices (Yahoo, keyed providers, or the user's own CSV). Demo generator remains only as a test fixture.

**Security / reliability**
- CSV exports are protected against spreadsheet formula injection.
- Provider responses cached for one hour across sessions (protects free-tier quotas); Sync is rate-limited to one global cache clear per 2 minutes.
- HTML injected into the page is escaped everywhere. Central logging (`src/log.py`); the max-Sharpe solver used is logged and shown.

**Engineering**
- GitHub Actions CI (ruff, pytest with coverage, pip-audit), Dependabot, Dockerfile, `pyproject.toml`, `requirements-dev.txt` (pytest moved out of runtime requirements).
- 146 tests (new: `tests/test_review_fixes.py`).

## Known limitations (not fixed here)
- Universe survivorship: live lists are today's top-N applied to past windows (needs a point-in-time data vendor).
- Flat-bps transaction costs; no spread, impact or ADV limits.
- Asynchronous market calendars are forward-filled across venues; FX uses NY-close rates.
- No predictive ML model; Black-Litterman not implemented.
- Yahoo Finance is unofficial and may rate-limit shared hosts; a licensed primary feed is recommended for production.
