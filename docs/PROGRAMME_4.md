# Programme 4.0 — post-audit remediation

Status vocabulary: Pending / In progress / Implemented, unverified / Tested /
Deployed / Independently verified / Blocked by source availability.
Deployment alone is never recorded as independent verification.

## 4.1 Statistical data completeness — Tested

- Interbank monthly history remains Jan 2017–Jun 2026 (114 months), bounded
  by the latest validated statistical-bulletin workbook (H1 2026, published
  13 Oct 2026; Q3 bulletin absent in all four languages on 2026-12-26,
  calendar-scheduled 31 Oct). Daily statistics are not aggregated into
  manufactured monthly observations. Dynamic bulletin discovery runs on every
  weekday release and rebuilds only on a newer reporting period or a changed
  workbook hash; `programme4.monthly_coverage` records the lag and monitor.
- Monthly monetary aggregates genuinely exist beyond June 2026 as individual
  CBU tables (dks index): discovered dynamically each release, identity-
  validated (M2 = national-currency money + FX deposits; M1 = M0 +
  transferable deposits), Feb 2013–1 Dec 2026 stocks (167 observations,
  published 14 Dec 2026). Failure preserves the baseline table. SIAT has no
  monetary/banking-liquidity substitute series.
- CBUSS: probe now makes at most two bounded attempts on transient failures
  (10 s timeout, 2 s backoff), never retries authentication/robots refusals,
  and classifies the source state explicitly
  (`source_temporarily_unavailable`, `access_restricted`,
  `no_validated_publication_yet`, `publication_candidate_unvalidated`,
  `under_methodological_review`). No public API is documented in the CBU
  announcement; no endpoint is invented and no CBUSS observations are
  imported. CBUSS failure never interrupts CBU collection.
- All 96 registered indicators are individually audited in
  `programme4.indicator_audit` (relevance, source availability, coverage,
  frequency, latest observation, lag, validation, unit, refresh mechanism,
  dependencies, revision policy, verdict). Freshness thresholds were not
  changed: 52 current / 25 awaiting / 8 source-unavailable / 11 under review.

## 4.2 Structural liquidity accounting — Tested; blank semantics Blocked by source availability

- Blank provision: the Statistical Bulletin convention (blank = nil) does
  not itself govern the daily web table, so no blanket rule is applied and
  the certified identity stays sparse (Q2 2026: 2/52 complete days; Q3:
  1/64), raw blanks retained. A narrow corroborated derived-zero layer is
  implemented (`programme4.corroborated_zero`, 63 days): official reviews
  state no provision demand in Apr–May and Jul–Aug 2026, the first 7 days of
  each window are excluded for term-provision spillover, and derived L is
  labelled derived/corroborated, never a published zero.
- Reconciliation against official quarterly averages (55.4 / 74.4 / 87.3
  trillion UZS) is unchanged in method: calendar carry-forward conditional
  means reconcile provisionally in five quarters, 2025-Q1 close, 2026-Q2
  unresolved. The method was not chosen to minimise differences; criteria
  were stated before judging (B10).
- Decomposition layers are separated in `programme4.decomposition_layers`:
  quarterly-average stock change, certified end-period stock change, and
  cumulative autonomous flows, each with its own published residual
  (Q3 2026 identity residual +0.3 trillion UZS, unexplained, not hidden).
  Cumulative flows are never reconciled directly against average-stock
  changes.
- Interbank turnover diagnostics (`programme4.turnover_diagnostics`)
  reproduce the audit discrepancy from reported cells only: Q2 2026
  169.126 vs official 175.0 (−5.874), Q3 159.9729 vs 160.0 (−0.0271)
  trillion UZS; neither is certified. The eight identical positive
  deposit/REPO days are preserved as published and flagged; attribution is
  unprovable from the export alone and official observations are not altered.

## 4.3 Forecast credibility — Tested

- Prospective observation-vintage archive (`programme4.vintages`): changed
  cells only, append-only across releases, with indicator, period, value,
  kind (first_seen/revised), retrieval timestamp, source URL and series
  hash, and release ID. Publication date is recorded as null with the note
  that the source does not publish it per observation. No historical
  availability is backfilled.
- Evaluation bases are separated in `programme4.forecast_performance`:
  final-vintage backtest (pseudo-real-time), reconstructed real-time
  (unavailable — no historical archive exists), and archived real-time
  forecast vintages scored against the latest revised actual, with
  first-published scoring beginning as the vintage archive accumulates.
- Forecast performance dashboard: Research → forecast operations panel now
  lists every archived forecast cell (forecast date, target, horizon,
  estimated target date, predicted, actual, error, method, vintage) with a
  full CSV; failures are published on the same terms as successes. Metrics
  (MAE/RMSE/bias/80% coverage) require ≥10 matured cells for a verdict.
- Benchmarks remain published; complex models replace them only through the
  pre-stated B25 selection rule. Calendar predictors (reserve maintenance,
  tax, Ramadan/Eid, holidays) are not added without verified dates and
  out-of-sample evidence.

## 4.4 Independent monetary intelligence — Tested; six indicators Blocked by source availability

Computed in `programme4.monetary_intelligence` with formula/limitations:
structural liquidity position, liquidity momentum (certified endpoints,
interval labelled), UZONIA–policy spread, liquidity absorption ratio
(absorption/correspondent dense; gross-operations share only where provision
is numeric), funding concentration, and deposit dollarization from the monthly
  aggregates table (FX deposits / (M2 − M0); 18.53% at 1 Dec 2026).
  Explicitly unavailable with the missing
input named: corridor position, credit-to-deposit ratio, deposit and credit
dollarization, real policy rate (the 5% target is not a CPI substitute),
credit growth momentum. No composite score is constructed.

## 4.5 Analytical homepage — Tested

Existing eight-section hierarchy retained (current conditions → structural
liquidity → momentum/funding → policy stance → drivers → history → outlook →
data quality), centred titles, no duplicated headings. Added: hero
interactive structural-liquidity chart (certified L, optional excess C−R)
inside the structural section, full-screen expansion on every dynamic chart,
recent automatically generated findings in the data-quality section, and
downloadable chart CSV/PNG with hover/keyboard tooltips via the shared
dynamic-chart component. Four languages preserved
(Ўзбекча / Özbekça / English / Русский); mobile render checked.

## 4.6 Self-maintenance — Tested; two owner workflow changes documented

Daily monetary data, bulletin/review discovery, revision checks, derived
recalculation, forecast generation/evaluation and post-deployment monitoring
run through the existing weekday release and public-monitor workflows.
Programme 4 artefacts are recompute-validated in release validation and the
public monitor. The Muse GitHub App cannot edit workflow files; the owner
changes still needed are: (1) a daily including-weekend discovery cron in
`bulletin-discovery.yml`; (2) confirming the dashboard-only publication path
enforces the same browser-regression gate as the release path.

## 4.7 Certification

See `docs/CERTIFICATION.md` (Programme 4.0 section) and the compact record in
`PROJECT_PROGRESS.md`. Unresolved: blank-provision semantics, CBUSS access,
monthly lag, Q2 reconciliation, corridor/CPI/credit/deposit ingestion,
first-published forecast scoring until vintages mature.
