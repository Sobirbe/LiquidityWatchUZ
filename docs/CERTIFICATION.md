# LiquidityWatch UZ — final certification pack (B34)

Status: **deployed and verified in production (2026-12-26, PR #38, release lw-39b4fc77fccc1107ab46).** B01–B34 are deployed and
verified live. B19–B33 are implemented and tested locally on branch
`feat/b19-i18n`; B34 deployment requires Sobir's GitHub approval cards
(push → PR → merge → release deploy → live verification). Nothing in this
document claims the local stack is live.

## Stack awaiting push (base: B18 live, `ad813e0` + progress `f9496c1`)

| Milestone | Commit | Evidence |
|---|---|---|
| B19 i18n | `fb1c279` | names_missing 58→0, 146 tests |
| B20 downloads | `902ea17` | bundle/codebook/Excel, 151 tests |
| B21 performance/a11y | `3a1ee60` | load 386.5→368.7 ms, 152 tests, Sprint 4 gate |
| B22 feasibility | `2b978e3` | 6 go / 42 conditional / 42 no-go, 157 tests |
| B23 benchmarks | `609d94a` | 384 diagnostics, 164 tests |
| B24 models | `bc19422` | 87/96 specs, ML rejected, 170 tests |
| B25 backtest | `932d3c9` | benchmark retained 44/48, 177 tests |
| B26 forecast publication | `28b98c9` | 6 cells, conformal bands, 183 tests |
| B27 simulator | `a6ce988` | accounting only, 190 tests |
| B28 operations | `5ef3ca5` | vintages/monitoring, 195 tests, Sprint 5 gate |
| B29 unit/coverage | `d76954b` | 204 tests, line coverage 78.7% |
| B30 regression | `c88d7f8` | goldens + browser matrix, 210 tests |
| B31 end-to-end | `6ec04b9` | genuine build 4m10s, candidate `lw-afc694a163d1524de9a7`, 213 tests |
| B32 resilience | `1692be8` | chaos matrix, 219 tests |
| B33 live verification | `89b75b6` | live = fresh CBU rebuild, 0 differing series |

53 files changed, +9,088/−270 lines vs B18 base.

## Verification summary

- Full unit suite: **219 tests passed** (~19 s). Browser smoke incl.
  320/390/768 × 4 languages × all tabs matrix: passed (~43 s).
- Line coverage 78.7% (8,624/10,961; stdlib `sys.monitoring`, B29).
- Genuine e2e candidate: registry 96, names_missing 0, downloads 20,238
  observations, forecasts 6 published cells, sample 50/50 (docs/E2E.md).
- Live B18 verified independently (docs/LIVE_VERIFICATION.md).

## Methodological limitations (carried, not hidden)

- Blank provision semantics unresolved: certified daily structural
  liquidity 352/740 days, no-go for forecasting; blank never zero.
- CBUSS not integrated (origin unavailable, no documented API); bulletin
  fallback is production source.
- Quarterly reviews 7 quarters: quarterly forecasting no-go; association
  withheld below n=8.
- Forecasts: only correspondent/UZONIA/spread 7/30d, benchmarks retained,
  pseudo-real-time backtest (no source vintages), conformal bands;
  complex models selected in 4 conditional cells only, research-only.
- 5 Uzbek terms native-review pending (docs/I18N.md); corridor bounds,
  signed FX flow, inflation/FX/deposits/loans/M1/M2 unavailable.
- Daily scheduled bulletin discovery and dashboard-release catalogue-count
  assertion need owner workflow-file edits (GitHub App cannot write
  workflows); release route works.

## Deploy procedure (on Sobir's approval)

1. Push `feat/b19-i18n`, open PR, wait checks (test ×2, browser, audit).
2. Merge (standing authorisation: Muse-created PR, checks green).
3. Verify main release run succeeds; do not report done on merge alone.
4. Fetch live snapshot/release/index; hashes must match manifest;
   `python -m liquiditywatch.e2e_audit` on live package vs B18 baseline.
5. Render live homepage/liquidity/research/methods desktop+mobile, all
   languages; check forecast labels and download centre.
6. Progress-record PR marking B19–B34 deployed/verified with release ID.
7. If deploy fails: last-known-good stays production; follow
   docs/RECOVERY.md failure matrix.

## Maintenance

- Weekday release refreshes data; forecast vintages append each release,
  degradation suppresses unreliable cells (B28).
- Monthly: check bulletin discovery change log, review extraction
  quarantine, registry freshness (delayed/source-unavailable counts).
- On CBU wording/schema change: fields become unavailable/quarantined,
  never filled; fix extractor + add fixture test before next release.
- Coverage audit and chaos matrix rerun before any major change:
  `python -m liquiditywatch.coverage_audit`,
  `python -m unittest tests.test_b32_chaos`.

## Programme 4.0 certification (2026-12-26)

- Implemented: 96-indicator machine-readable audit (thresholds unchanged);
  monthly monetary-aggregates discovery/ingestion (Feb 2013–1 Dec 2026,
  identity-validated); CBUSS bounded retries + explicit source states;
  turnover diagnostics reproducing Q2 −5.874 / Q3 −0.0271 trillion UZS;
  narrow corroborated derived-zero layer (63 days, raw blanks retained);
  decomposition layers separated with residuals published; prospective
  observation-vintage archive; forecast-performance dashboard with separated
  evaluation bases; monetary-intelligence indicators incl. deposit
  dollarization 18.53% (1 Dec 2026), five indicators explicitly unavailable,
  no composite score; homepage hero chart + full-screen dynamic charts.
- Tests: 225 passed locally with genuine hash-pinned fixture (219 baseline
  + 6 Programme 4.0). Audit commits 3c2c7ce, 9e68433, 1b6c386, 5f7630c,
  ff068ad preserved on main ff068ad base.
- Statuses: 4.1 Tested (CBUSS Blocked by source availability from this
  environment); 4.2 Tested (blank semantics corroborated only narrowly);
  4.3 Tested (first-published scoring prospective); 4.4 Tested (five
  indicators Blocked by source availability); 4.5 Tested; 4.6 Tested (two
  owner workflow changes documented in docs/PROGRAMME_4.md); 4.7 this record.
- Deployment identifiers and live verification are recorded in
  PROJECT_PROGRESS.md after merge; deployment alone is not independent
  verification.
- Remaining: CBUSS live-browser verification, corridor/CPI/loan-stock
  ingestion, Q2 turnover gap cause, Q1 component inconsistency, matured
  forecast vintages, daily discovery cron (owner workflow edit).
