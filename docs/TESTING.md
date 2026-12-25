# Testing and coverage (B29–B30)

## Commands

```sh
python -m unittest discover -s tests -q          # full unit suite
python -m liquiditywatch.coverage_audit           # stdlib line coverage
python -m liquiditywatch.coverage_audit --json /tmp/coverage.json
/tmp/lw-venv/bin/python tests/dashboard_browser.py   # browser smoke (Playwright venv)
```

Dependencies are exactly `requirements.txt` (pandas, lxml, openpyxl) plus
Playwright for the browser smoke. Coverage uses CPython 3.12
`sys.monitoring` LINE events — no coverage package is added. It is **line**
coverage only; branch coverage is not claimed.

## B29 coverage audit (2026-12-25, local)

204 tests passed; **8,624 / 10,961 executable lines = 78.7%** across
`liquiditywatch/*.py` (79.5% excluding the `verify_live` CLI and the
coverage tool itself). Lowest modules are CLI/orchestration code exercised
end-to-end in B31 rather than by unit fixtures: `verify_live.py` 0%,
`public_monitor.py` 25.9%, `policy.py` 31.1%, `release.py` 34.1%,
`historical_pages.py` 35.7%, `history.py` 52.1%. Analytical modules are
85–98% (comparisons 95.3%, decomposition 98.3%, commentary 96.3%,
backtest 94.2%, feasibility 94.1%). The coverage run takes ~95 s because
LINE events slow the backtest recomputation; the plain suite is ~20 s.

## What B29 added

- Download boundary (`acquire.py`, reused by `history.Fetcher`): exact
  official HTTPS host only (SSRF lookalikes, credentials, non-443 ports,
  fragments, whitespace/backslash and trailing-dot hosts rejected), every
  redirect and the final URL re-validated, bounded size (declared
  Content-Length and actual bytes; oversized bodies raise, never truncate),
  payload-type validation (XLSX must be a real workbook ZIP, PDF magic,
  HTML markup, JSON parses — HTML-as-workbook is quarantined), bounded
  exponential backoff with full jitter honouring capped `Retry-After`,
  retrying only 408/425/429/5xx and transport errors.
- Deterministic fuzz: random garbage never parses as daily/bulletin data;
  malformed bulletin titles rejected.
- Property checks: identity arithmetic over 200 random component sets with
  missing-provision null propagation; comparison transforms preserve matched
  periods; benchmarks finite-or-unavailable over random gapped training
  data; business-day targets always Mon–Fri; timezone-offset equivalence.

Existing suites already cover discovery quarantine, revisions/idempotence,
units/stock-flow guards, missing-never-zero, identities, forecast leakage
(future-perturbation invariance) and tamper rejection per module.
