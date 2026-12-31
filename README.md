# LiquidityWatch UZ

Independent monetary policy and banking liquidity observatory for Uzbekistan.

**Public dashboard:** https://sobirbe.github.io/LiquidityWatchUZ/

The trilingual (Uzbek Latin, English, Russian) dashboard combines historical data exploration, policy-rate transmission, banking liquidity, interbank market structure, reports, a reproducible data catalogue and a compact Research & Analysis section. Figures come from publicly available Central Bank of Uzbekistan releases. This is an independent research project, not an official CBU publication.

## Data and reproducibility

- Python / SQLite ingestion, source-specific validation and original files retained during the collection run. Raw downloads and private runner databases are not published.
- The `public-data` branch stores the last verified normalized snapshot and `release.json` audit manifest. The live site's `index.html` is independently hash-checked against its own deployment manifest; the live snapshot must match the persisted snapshot.
- Historical coverage varies by indicator. The catalogue shows actual ranges and CSV downloads; missing or disputed values are never filled with zero. Concentration is sourced from quarterly reviews, not reconstructed bilateral transactions. Monthly data link to the source bulletin collection rather than exact per-observation editions.
- Statistical reports and transmission comparisons are descriptive drafts, not causal estimates or official policy recommendations. See the methodology centre for limitations and sources.

## Research & Analysis

The research section compares monthly changes in effective policy rates and published interbank deposit rates, plus year-on-year changes in national inward transfers and interbank deposit turnover or correspondent-account balances. It uses exact calendar-month pairs, ±6 month lags, and Pearson correlations only for at least 12 matched transformed observations with nonzero variation. Both dates must lie in the selected analysis window. Results are descriptive, not causal or significance-tested.

`dashboard/research-input.json` is an independent, reviewed snapshot of RemitWatch's 93 national monthly inward-transfer observations (2019-01–2026-09), with original CBU links, observation status, release dates where known, and pinned Git blob identities. No live connection or automatic synchronization is required; future RemitWatch revisions must be imported and reviewed explicitly. Monthly balance means require at least 15 available daily observations and exclude the latest recorded month; policy-rate monthly means require coverage of every calendar day. CSV exports preserve exact matched dates, raw units, transformation bases, source references and vintage identifiers. Inflation, lending, money supply and fiscal series remain deferred pending verified historical data.

## Operations

| Workflow | Schedule (Tashkent time) | Purpose |
|---|---|---|
| LiquidityWatch release | Weekdays at 18:45 | Discover the latest CBU statistical bulletin, probe CBUSS compatibility, retrieve four daily sources, check 50 sampled values, validate candidate, persist and deploy. |
| Public dashboard health check | Weekdays at 21:45 | Check live file hashes, persisted-snapshot identity, source audit and freshness thresholds. |
| Dashboard publication | Dashboard code changes / manual run | Browser-test Uzbek, English and Russian using the verified snapshot before deployment. |

GitHub scheduled workflows may start later than the stated time. Trigger workflows manually from the Actions tab if needed. A failed data collection or validation does not overwrite the last successful snapshot. Failure after persistence can leave the live site behind the verified branch; the health check detects this. Delivery verification is independent of CBU publication: it cannot establish whether new data were published.

Health thresholds: snapshot verification older than five calendar days or any required daily series endpoint older than ten calendar days requires attention. These are operational thresholds, not CBU publication deadlines. Monthly and quarterly cutoffs are explicitly displayed; longer-period collection is not yet fully automated. Historical workbook and quarterly review updates still require review. A stale-data warning on the dashboard preserves the last known values.

If a check fails, review the relevant Actions log; distinguish retrieval failure, stale data, discrepancies and a deployment mismatch. Do not modify values to force a release. If only deployment failed, use the dashboard publication workflow to publish the last verified persisted snapshot, after the tests pass.

Before institutional publication, confirm attribution and applicable redistribution terms for the official source data, and arrange editorial review of research conclusions. No institutional endorsement is implied.

## Development

```sh
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

See `PROJECT_PROGRESS.md` for implementation and verification status.

Quarterly Money Market and Liquidity Reviews are discovered from the official CBU archive during each release (`python -m liquiditywatch.liquidity_review --root data` runs the same import standalone). Extracted values keep their measure type (quarterly average, cumulative quarterly flow or end-period), PDF page reference and SHA-256; unavailable fields stay unavailable and ambiguous extraction is quarantined. A review-source failure preserves the previously verified quarterly data and is recorded in the release manifest.

Autonomous liquidity factors (B11) are classified as observed contributions, gross flows/volumes, stocks, valuation stocks, a labelled proxy, reserve-requirement parameters, or explicitly unavailable. Only contributions CBU states explicitly carry a signed liquidity contribution; monetary-gold and net-foreign-asset revaluation is never treated as a flow, and government spending is not assumed to create bank liquidity outside documented channels. See `docs/AUTONOMOUS_FACTORS.md`.

Bulletin discovery is publication-aware: `python -m liquiditywatch.bulletin_discovery --validate-workbook` reads the official CBU statistics listing, identifies the latest non-future reporting period, validates every XLSX candidate for table 4.1.1, and reports quarantined or ambiguous candidates without importing them.

CBUSS compatibility is monitored, not integrated: `python -m liquiditywatch.cbuss` checks robots.txt and the announced https://cbuss.uz/ origin once, records catalogue/download/auth/JS-shell signals in the release manifest, and fails safe. The CBU announcement describes DataBank Excel/CSV downloads, a publication calendar and metadata, but direct catalogue access was unavailable on 2026-12-25 and no public API is documented; bulletin acquisition remains the production source until CBUSS exports are schema- and overlap-validated.

Each release snapshot carries a centralized indicator registry (`indicator_registry`) with source, frequency, unit, definition, expected publication lag, latest observation/retrieval, coverage, revision policy, validation status, dependencies and source-specific freshness status for every published indicator. Expected lags are operational monitoring thresholds, not official CBU deadlines; the catalogue shows each indicator status and latest observation.

Release integrity (B07): each candidate package is staged, hash-verified and
renamed into place atomically; an existing package is never overwritten and a
failed build leaves the last-known-good snapshot as production. Every release
carries a `release_id`, the previous release's identity and snapshot SHA-256,
and a bounded revision log (observations added/removed, values revised or
becoming missing/available) in both the snapshot audit and `release.json`.
Raw source files are stored content-addressed and hash-reverified before
reuse. Verify or recover a package with
`python -m liquiditywatch.release_package verify|promote`; see
`docs/RECOVERY.md` for the runbook.

Structural liquidity (B09): each snapshot carries `structural_liquidity`, the
daily identity L(t) = C(t) - R(t) + A(t) - P(t) from the CBU Money Market and
Liquidity Review definition (2026 Q2, p.4), with R derived as C - (C - R).
It is computed only where every same-date input is a validated outstanding
stock; blank provision cells make the day unavailable, never zero, so the
series is sparse and labelled under review in the indicator registry. The
quarterly conditional proxy in release diagnostics (blank provision treated
as zero) remains experimental and uncertified. B10 adds
`structural_reconciliation`: certified, conditional, component-implied,
calendar carry-forward and weekday-denominator quarterly means compared
with official review averages under pre-stated rounding/close/unresolved
criteria, in the snapshot, manifest, liquidity view and CSV. Calendar
carry-forward with blank provision near zero reconciles five of seven
quarters within rounding (provisional); 2026Q2 remains unresolved due to
quarantined source rows. See docs/STRUCTURAL_LIQUIDITY_METHOD.md. B12 adds
`liquidity_decomposition`: dL = dC - dR + dA - dP as three separate
layers — quarterly-average identity change with published residual, a
partial autonomous signed-flow account (budget total, cash,
government-securities net impact; budget components memo only, signed
FX/gold-net unavailable, residual and completeness shown), and exact
certified daily endpoint decompositions — in the snapshot, manifest,
registry, liquidity-view waterfall and CSV. See
docs/LIQUIDITY_DECOMPOSITION.md. B14 adds `commentary`: deterministic
automated commentary from snapshot facts only — 13 labelled claims
(observed / accounting / association / interpretation / unavailable) in
Uzbek, English and Russian with residuals and completeness published, no
forecast and no causal association language — in the snapshot, manifest,
Reports view and TXT/CSV/JSON downloads. Validation recomputes every claim
from the snapshot. See docs/COMMENTARY.md. B17 adds
`liquidity_regimes`: a descriptive rule-based historical regime
classification (not an official CBU assessment) — deficit /
near-balanced / surplus split by accounting composition, monthly only
with sufficient certified coverage, official quarterly averages
separately, sensitivity bands and funding-pressure overlays published.
See docs/LIQUIDITY_REGIMES.md. B18 adds `comparisons`: a
matched-date comparison panel in Research for two to four validated
series within one frequency (66 available in the 2026-12-25 snapshot:
25 daily, 12 monthly, 29 quarterly), with level (single axis, same
units only — no dual axes), index100, z-score and standardised
transforms on the matched sample, Pearson/Spearman association with
matched counts (not computed below n=8, never causal), toggleable
institutional-break annotations, accessible matched table and
CSV/PNG downloads. Corridor bounds, inflation, the exchange rate,
total bank deposits/loans and broad aggregates stay explicitly
unavailable. See docs/COMPARISONS.md. B19 centralises multilingual
names in `liquiditywatch/i18n.py` (review/derived/unavailable names,
measure labels, Uzbek script conversion) and registers every frontend
dictionary in one `I18N` object; Uzbek Cyrillic and latest Latin
(ö, ğ, ş, ç) are generated from base Uzbek, catalogue labels/search and
units are localised, and no uz/ru name slots remain missing. See
docs/I18N.md. B20 adds a download centre (Data & methodology →
catalogue): tidy observation CSVs by frequency, codebook, deduplicated
sources, revisions, quality, manifest with SHA-256 hashes, citation,
methodology, an Excel workbook and a full ZIP bundle, generated
client-side from the verified snapshot; missing values stay blank with
a quality flag, never zero, and unit/definition/source appear once in
the codebook. `python -m liquiditywatch.downloads --snapshot
snapshot.json --out dist-data` regenerates the same bundle
deterministically. See docs/DOWNLOADS.md. B21 is the mobile/performance/accessibility
pass: lazy tab rendering, pixel-bucket chart downsampling with full
hover/keyboard geometry, resize guard, content-visibility, skip link,
roving-tabindex keyboard nav, 40px touch targets, table header scope,
reduced-motion support; measured before/after in docs/PERFORMANCE.md.
B22 adds `forecast_feasibility`: a target-by-target, horizon-by-horizon
go/conditional/no-go audit for forecast research under criteria stated
before judging (sample, missing share, recent coverage, origin age,
breaks, seasonality, ADF stationarity, publication lag, leakage). No
forecast is published; a published forecast stays no-go until B25
backtesting and B26 interval validation. Certified daily structural
liquidity and every quarterly target are no-go in the 2026-12-25
snapshot; only correspondent balances, UZONIA and the spread are
go-research at 7/30 days. See docs/FORECAST_FEASIBILITY.md.
B23 adds `forecast_benchmarks`: experimental parsimonious benchmarks
(last, mean, moving average, seasonal naive, drift, damped drift,
exponential smoothing, AR(1)) as pure training-window functions with
preliminary expanding-window rolling diagnostics (MAE/RMSE/MASE/bias/
directional accuracy) for B22 go/conditional targets only. No
current-origin future values are published and lowest-MAE labels are
descriptive, not model selection. See docs/FORECAST_BENCHMARKS.md.
B24 adds `forecast_models`: experimental advanced-model
specifications (ARIMA/SARIMA by BIC, direct ridge ARDL with lagged
origin-known predictors, VAR in differences with BVAR-style
shrinkage for complete systems, Kalman local linear trend, damped
Holt ETS; nonlinear ML rejected with reasons) for B22 go/conditional
targets only, pure Python, selection inside each training window.
No current-origin future values are published; model-vs-benchmark
selection is the B25 backtest. See docs/FORECAST_MODELS.md.
B25 adds `forecast_backtest`: chronological expanding-window
rolling-origin evaluation of benchmarks and advanced models
(MAE/RMSE/MASE/bias/directional accuracy, conformal interval
coverage from past errors known by each origin, Diebold-Mariano and
block-bootstrap comparisons, half-sample/break-split stability)
under a pre-stated selection rule. On the 2026-12-25 snapshot the
benchmark is retained in 44 of 48 target-horizon cells; the four
complex-model selections are conditional/research-only, and all six
go-research cells retain a benchmark eligible for B26. No
current-origin future values are published. See
docs/FORECAST_BACKTEST.md.
B26 adds `forecast_publication`: a LiquidityWatch model
projection (not an official CBU statistic or forecast) for the six
B25-eligible cells only — correspondent balances, UZONIA and the
spread at 7/30 days, benchmark retained — with conformal 50/80/95%
bands from past rolling-origin errors, origin/target dates,
backtest MAE/coverage and input hashes. Conditional complex
models stay research-only; daily structural liquidity stays
unavailable; stale origins and unreliable intervals are suppressed
under pre-stated rules. See docs/FORECAST_PUBLICATION.md.
B27 adds `scenario_simulator`: an accounting simulation (not an
econometric prediction or causal estimate) on the latest certified
identity L = C - R + A - P. Fiscal/TSA, FX/gold and cash shocks move
L one-for-one; absorption/provision reshuffle composition and leave
L unchanged; reserve-ratio scenarios require a labelled
user-assumed reservable base (unavailable in the snapshot) and
UZONIA pass-through is a user assumption. Presets, bounded custom
sliders/inputs, waterfall, component table, CSV/PNG. See
docs/SCENARIO_SIMULATOR.md.
B28 adds `forecast_operations`: append-only projection vintages
with content hashes, realised-error monitoring of matured vintages,
pre-stated degradation rules (coverage/MAE) recommending
suppression, and last-known-good recovery that labels stale or
degraded vintages suppressed rather than republishing them as
current. Refresh runs through the existing release route; no
workflow files are edited. See docs/FORECAST_OPERATIONS.md.

## Licence

Own work is released under CC BY 4.0; source data keep their own terms. See [LICENSING.md](LICENSING.md).
