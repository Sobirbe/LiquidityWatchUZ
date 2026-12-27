# LiquidityWatch UZ — Phase 1
- Python/SQLite foundation; private local raw archive; code-only public GitHub repo.
- Four official CBU full-history exports fetched and parsed on 2026-12-20 (Tashkent time). UZONIA 2022-01-05 onward; deposits and aggregate liquidity 2024-01-03 onward; REPO earliest accepted date 2024-01-05 (3–4 Jan conflicts).
- 50 seeded nonblank value comparisons across four currently displayed CBU tables, separate exports and stored observations: 50/50 matched. This is a recent-page sample, not a random sample across the entire history.
- 8 local unit tests pass, including schema drift, duplicate quarantine, blanks, and mismatch detection. GitHub test run 50659228131 passed.
- Daily numeric records: 12,223; 3,939 explicit blank cells. Raw files and database were kept in the execution workspace, not published.
- QA: 42 UZONIA duplicate warnings; deposit invalid date and 9 other warnings; REPO 2 conflicting dates and 2 empty rows; 9 reserve-deviation dates flagged. Eight matching positive deposit/REPO rows warrant source investigation.
- Diagnostic reported-cell turnover sums: Q2 2026 169.126 tn vs official 175 (material); Q3 159.9729 vs 160 (close). Neither certified: blank semantics/missing days/possible copies unresolved.
- Live weekday audit run 50659228010 succeeded: 50/50 sampled cells and all four sources; no public raw-data artifact or persistent production DB yet.
- Historical bulletins 2018 and 2019: table 4.1.1, 36 distinct months Jan 2017–Dec 2019, 108 distinct monthly deposit values (turnover and balances in bn UZS, weighted rate in percent). All 36 overlapping 2018 cells agree between editions. Separate source IDs preserve provenance.
- Historical backfill now supports 2018–2023 annual editions, automatically locates table 4.1.1, preserves edition conflicts and reports coverage/overlap. Nine local tests passed; the 2020–2023 live run is not verified yet (50659573115).
- Historical display-page sampler added: 50 observations across 12 independently retrieved pages, three page strata per source. Ten local and GitHub tests passed; live result pending (50659632267).
- New quarter cross-check: 2026 Q3 deposits 43.199 vs 43.2 tn, REPO 116.7739 vs 117 tn. Conditional surplus proxy (reserve deviation + absorption - provision, provision blanks assumed zero for diagnostic only): Q2 74.5671 vs 74.4 tn (52 eligible days, 50 blank provision days), Q3 87.4222 vs 87.3 tn (64/63). Differences <0.23%, but not certified; missing dates, official averaging and blank semantics unresolved. Eleven local tests pass.
- Next: verify both historical workflows, confirm policy-rate workbook schema, extend beyond 2023 and other sources, validate sample across historical strata, establish provision/blank convention, reconcile surplus and mismatches, establish authorized persistent storage and release permissions. Phase 1 not closed.

## Follow-up
- Historical run 50659573115 parsed 2018–2021 editions (2017–2021) before 2022 schema failure. Official 2022 edition publishes only that year's 12 months; parser now enforces that specific schema. 
- Historical sample run 50659632267 matched 25/25 (UZONIA + deposits), then failed retrieving REPO due to connection refusal. Added bounded retries for transient network failures (not permission or rate-limit errors).
- Historical policy/refinancing rates extracted from the 2018 and 2019 bulletins: 26 intervals from 1994-05-02 to 2019-12-31, excluding the explicit 1996-12-02 to 1996-12-31 gap. Latest period capped at the bulletin date, never extrapolated. Live 2023 bulletin and current workbook discovery workflow added. 14 local tests pass.
- Dashboard foundation: offline single-file renderer from read-only SQLite, no raw dataset in Git. Four horizontal sections, Uzbek/English/Russian, year/90-day selection, latest observations and source links. Missing cells are null; conflicting monthly editions remain null; policy intervals rendered strictly within published dates. Preview covers local 2022–2026 daily, 2017–2019 monthly and 1994–2019 policy intervals, not newly backfilled CI data. 15 Python tests and 27 simulated browser view/language combinations passed; actual local Chromium binary unavailable, GitHub browser workflow added. Preview is not deployed or live.
- Policy audit run 50660013371 succeeded: 2023 bulletin verified 32 intervals through 2023-12-31, same 1996 gap; official workbook discovered with four translated sheets, schema and current open interval beginning 2025-03-24 confirmed. Full workbook importer now validates exact interval agreement across all four sheets and the 2023 bulletin; live import pending. 16 local tests pass.
- Remediated historical audit run 50660013472 succeeded: 84 monthly periods Jan 2017–Dec 2023, 252 distinct cells, 144 overlap cells match, zero conflicts and zero missing months. Workflow data are ephemeral; not yet included in the private local preview. Dashboard Chromium test run 50660286276 and 15-test CI run 50660286279 succeeded. Latest full workbook import 50660394760 and historical sample rerun 50660013370 pending.

## Concentration milestone
- Historical stratified sample rerun 50660013370 succeeded: 50/50 comparisons, all four sources. Together with the recent 50/50 sample, 100 checked cells match.
- Full workbook test 50660394760 found mismatch against 2023 bulletin. Changed reconciliation to compare days, record exact dispute periods and both source values, retain both raw sources, exclude disputed dates from displayed policy series. A live retry is required.
- CBU report supplied by user, p.14: original chord diagrams show bilateral anonymized bank flows, unavailable from the daily aggregate exports. No network reconstruction or inferred edges. Added source-linked top-three borrower/lender shares from seven official quarterly reports (2025 Q1–2026 Q3), 14 published values. Q3 2026 = 66% borrowing and 46% lending, -8 and -5 percentage points vs Q2. New trilingual horizontal Concentration tab has two rings, quarter selector, trend table, and explicit limitation.
- Six targeted local tests passed, JS syntax checked. Full regression and browser CI pending. Local preview still offline and excludes ephemeral CI datasets; production persistence, wider historical data and authorization for publication remain open.

## Release milestone
- Policy audit 50661604683 succeeded: full workbook 1994–2026 with 34 intervals; 10,441 matching days across 2023 bulletin, four dispute spans (Dec 1996, Jan–Oct 1997, May and Jun 2000) excluded from chart; 14% since 2025-03-24. Ring browser CI and all 18 tests passed.
- Release workflow: weekdays 13:45 UTC; fresh 50 sample comparisons, historical PDFs (2018–2025 September on first build or explicit backfill; subsequently reuse verified monthly snapshot), policy workbook/reference reconciliation, concentration table, minimum coverage and freshness guards. Only normalized public statistical observations and source-linked audit metadata are persisted on public-data branch; raw PDFs/XLSX/SQLite stay runner-local. Candidate passes manifest hash and exact-file checks before non-forced push. Previous successful data remain if build fails. GitHub Pages deployment is attempted separately after persistence. 2024 and Sep 2025 public bulletin sources identified; live parse not yet verified. Offline template labels remain distinct from published release. Deployment and first full release pending.
- GitHub Pages settings changed to GitHub Actions, with the saved-source confirmation verified in the browser. Foundation and dashboard browser CI on 6bf7688 passed; initial release run 50664177965 still building. The site is not yet verified live.
- Official H1 2026 statistical bulletin workbook discovery workflow added (f8b14c2); schema inspection only, no unvalidated values imported. Official CBUSS portal announced 2026-12-02 (https://cbu.uz/en/press_center/releases/5096992/), offers monthly statistics and CSV/XLSX exports with metadata; direct access not yet verified. Investigate as potential ongoing replacement for monthly bulletin PDFs.
- First release run 50664177965 validated all daily sources (50/50 checks) and PDFs through 2023, then safely stopped at an HTTP 404 on the 2024 PDF; no public output was persisted. Discovery run 50664404898 succeeded: official H1 2026 workbook contains sheet 4.1.1, same three indicators/units, starting in 2020. Replaced unverified 2024/25 PDF links with source-discovered workbook, enforcing Jan 2020–Jun 2026 coverage and published-precision overlap checks; older compatible PDF values retained and material conflicts quarantined. Release now requires 114 monthly dates from Jan 2017–Jun 2026. Five targeted local tests passed. New release commit 7540869 awaiting live validation; not yet confirmed deployed. Older monthly PDFs' independent checks still applicable; newer workbook values not yet independently verified against daily samples.
- Added independent monthly cross-check (50665270252): compare all 30 Jan 2024–Jun 2026 workbook turnover months with numeric daily deposit cells; record missing/blank cells and discrepancies, never certify daily-derived totals. Separately discover September 2025 official PDF and compare its 63 indicator cells against H1 2026 workbook at published precision. Daily export cannot validate weighted interest rate or outstanding balance; those need bulletin comparison. Seven targeted local tests passed, full repository CI on 7540869 passed; first release 50665020295 and cross-check still awaiting live results.
- Release 50665020295 and cross-check 50665270252 failed on workbook header placement; discovery had omitted empty separator rows. Fixed parser to skip blank rows while retaining exact headings/units and coverage checks. First release may publish verified 2017–2023 monthly PDF history if the new workbook is unavailable or invalid; this status and actual monthly endpoint are displayed in all languages and manifest. Explicit full refresh still fails on unavailable workbook, and prior coverage never regresses. Five local targeted tests passed, including blank separator rows and fallback/regression guards. Release 50666468156 queued; verify before claiming live.
- **First public deployment succeeded:** release 50666468156 build, persist and deploy all succeeded. Public-data manifest confirms 21 series, 114 months Jan 2017–Jun 2026, 78 workbook months, 144 rounding-compatible overlap cells and zero workbook conflicts; 50/50 daily samples, daily observations through 2026-12-17. Public dashboard https://sobirbe.github.io/LiquidityWatchUZ/ opened successfully in live browser; overview and concentration tab verified (Q3 66%/46%). Full 25-test CI passed. Independent 2025 PDF/daily turnover cross-check remains to be rerun with repaired parser; quarterly publication automation and additional historical indicators pending.

## Roadmap 2.0
Historical exploration first, followed by policy transmission, liquidity decomposition, interbank concentration, multilingual reporting, reliability, macro linkages, econometrics and scenarios. Bilateral networks require suitable data. Preserve the existing ingestion, audit and trilingual dashboard.
- Explorer increment 6897a09, deployed via 50668010510 using the verified snapshot. History > Compare periods, nine indicators, two date ranges, shared scale, indexing, population SD of levels, change and mean, CSV and PNG. Chromium passed at 1240px UZ and 390px EN/RU. Policy uses calendar days. Comparison uses available observations independently, no matching of sample durations.
- Remaining: independent monthly reconciliation, additional series, frequency controls, multi-indicator overlays, rolling metrics, seasonal heatmaps, sourced event timeline, policy spread and decision windows. No model-based claims.

- Explorer f1195ef deployed, workflow 50709299262 passed including paired rate overlays and official links on desktop/mobile. Same-unit/frequency pairs use shared dates, independently rebased on first common positive observations per period, primary statistics and paired CSV. Selected CBU announcements 2022-03-17, 2024-07-25, 2025-03-20 are separate from effective dates. Broader macro events, rolling statistics and monthly audit remain open.

- Historical analytics fa77766 deployed and tested in 50709770029. Compare periods supports primary-series rolling means, population SD of successive changes, full-history midrank percentiles, and monthly mean heatmaps on shared colour scale. Windows use 7/30/90 observations or 3/6/12 monthly records before date filtering. Explicit nulls reset windows. Absent dates are not imputed. Next: policy transmission spread and decision windows.

- Transmission c59ac5e deployed 50710302067. UZONIA minus effective policy in pp, consecutive same-sign observations, 90-day view, six sourced announcements, −30 vs +7/30/90/180 calendar days excluding day zero from means. CSV includes day zero where observed. Overlap notices cover selected announcements only. Descriptive, no causal inference. Chromium checks include all windows and exported arithmetic.

- Banking liquidity circulation deployed (50711010450). Four reported stocks/deviations plus implied reserve target (correspondent minus deviation), earlier observation changes, historical midranks through the chosen date, monthly means and CSV. Flow quantities and net surplus remain unavailable. Tested date switching, blank vs zero, CSV cutoff and mobile layout. Partial months reflect available observations only.

- Market structure deployed 50714516232. Quarterly reported deposit/REPO and maturity shares, source-linked top-three shares and changes, missing cells and suspect rows, CSV. Q2/Q3 2026 reproduced 169.126/159.9729 tn against official 175/160. Missing dates and blank semantics remain unresolved. Test suite passed.

- Reports deployed 50715168619. Trilingual statistical drafts generated on demand from latest verified snapshot, previous observation / trailing seven days / completed calendar months. Daily turnover sums provisional. Historical selections reflect revisions, no fixed vintage archive. CSV and A4 print tested in Chromium. Longer editorial briefs and researcher review remain outstanding.

- **Data & methodology centre** (24ef463, deployed 50746021243): 24 indicator entries, 16,553 records in current public snapshot including missing values and four disputed policy periods; coverage, units, source links, CSV per indicator/all, transparent formulas and discrepancy tables. Monthly exports identify the bulletin collection, not unrecorded observation-level editions; source hashes and release audit remain available. Uzbek Latin copy revised across all modules for natural economic terminology; EN/RU retained. Expanded Chromium tests (50746308097) passed at 1240px UZ and 390px EN/RU, covering catalogue/downloads, missing values, disputed periods, source scope and prior module regressions. Next: reliability and public-launch preparation, then macro linkages subject to verified data availability.

- **Reliability / launch readiness** (9ef9641): independent weekday 21:45 Tashkent public Pages health check compares live manifest hashes, persisted public-data snapshot identity, coverage and 50-cell sample audit; no writes/data mutation. Stale warning in all languages (snapshot >5 days or daily endpoint >10 days; operational thresholds, not proof of a new CBU release). Live monitor 50747814271 succeeded; eight monitor tests and data foundation regression passed. Updated dashboard deployed 50747792573 after expanded desktop/mobile browser tests; README now documents recovery, scheduling, source attribution and outstanding institutional publication review. Release workflow now verifies baseline hash and candidate package before persistence; live rebuild 50747973220 succeeded (build, candidate preflight, persistence, deployment). All four daily sources advanced to 2026-12-18 with 50/50 sampled matches. Independent public health check 50747814271 attempt 2 passed on the new live snapshot. Monthly workbook and quarterly review updates remain only partially automated. Next: macro linkages / RemitWatch integration with verified frequency alignment and independent datasets.

- **Research & Analysis / Tadqiqot va tahlil** (32ccace, deployed 50750414762): compact trilingual section, exact monthly matching, selectable dates and ±6 month lags, Pearson coefficients with paired counts (minimum 12; no causal/significance claims), two CSV exports and original/base values with source and vintage fields. Three relationships: policy vs weighted interbank deposit rates (113 same-month paired changes, Feb 2017–Jun 2026); inward transfers vs deposit turnover (78 YoY pairs, Jan 2020–Jun 2026); transfers vs correspondent account balances (20 YoY pairs, Jan 2025–Sep 2026, min 15 daily observations/month, latest recorded month excluded). Policy monthly means require all calendar days. RemitWatch pin: 93 reviewed observations Jan 2019–Sep 2026, source blob 8aaf019c06d29de52b5005ad5e6d3b3f431f676d, registry e7427fd906ca8d359b4660f405047251f7df86d0; original series blob verified, individual primary CBU PDFs not independently reopened in this increment. Separate static pin, no runtime dependency or automatic cross-project sync. Local JS arithmetic and three Python input tests passed; full Chromium regression (1240px UZ, 390px EN/RU) and deployment passed after extending transient download-test timeout. Inflation, credit, monetary aggregates and fiscal series are deferred pending validated monthly sources; advanced econometrics remain deferred pending identification/diagnostics. Next: expand verified monthly series selectively and review research use cases, rather than add standalone macro or stress modules.

- UI refresh e2c86b7 deployed 50794537157. UWED-inspired cool neutral panels, custom brand mark, system sans typography and horizontal tabs. Browser and foundation tests passed. No data or calculation changes.

- Language selector deployed 50795007631. Standard Uzbek retained, alternate Latin (ö/ğ/ş/ç) and Cyrillic generated from Uzbek strings. Five language/script cases passed Chromium checks. System picker fallback, local preference. Manual linguistic review pending.

## Master Implementation Programme B01–B34

Authoritative milestone record from 2026-12-25. A milestone is not complete
because a specification exists; statuses below reflect implemented and tested
work only.

| Milestone | Status | Actual implementation / next task |
|---|---|---|
| B01 | Deployed and verified | Dynamic discovery from https://cbu.uz/en/statistics/; reporting-period parsing for annual/interim titles; deduplication; future-edition exclusion; every latest XLSX candidate downloaded and validated; invalid/ambiguous candidates quarantined; revision detection by SHA-256. Daily scheduled workflow still requires a workflow-file change (GitHub App lacks workflows permission); weekday release performs discovery meanwhile. |
| B02 | Deployed and verified | Removed fixed 2026 workbook page, 2020–2026 parser range, June 2026 coverage and release cutoff. Workbook coverage is January-starting, contiguous, non-future and must end at the discovered edition period; release rebuilds history for a newer period or changed hash and preserves baseline on discovery failure. |
| B03 | Deployed and verified | Idempotent revision-preserving reconciliation: observation_revision provenance (period, indicator, original/revised, publication/reporting dates, retrieval, URL/hash, reason, status), historical_current view, newer-edition precedence, same-edition conflicts quarantined, older editions superseded, missing periods preserved, rounding-compatible PDF/XLSX preserved without replacing print, transactional imports. Next after shipping: B04. |
| B04 | Deployed and verified | Automatic discovery/extraction of official CBU Money Market and Liquidity Reviews (2025Q1–2026Q3, 141 validated observations): structural liquidity, reserve averaging, correspondent balances, excess liquidity, net policy position, deposit/repo/intraday operations, interbank turnover, concentration/HHI, budget/cash/government-securities/gold/FX autonomous factors where stated. Measure types separated (quarterly-average stock/daily balance, cumulative quarterly flow/volume, end-period); page references, evidence, SHA-256 provenance; conflicts and arithmetic failures quarantined; missing fields unavailable, never zero. Release import with baseline preservation on source failure; snapshot/catalogue integration. Next: B05 CBUSS compatibility. |
| B05 | Deployed and verified | CBUSS compatibility probe/monitoring, not integration: official announcement verifies DataBank, Excel/CSV downloads, publication calendar, metadata and indicator-frequency updates, with no public API documented. Direct cbuss.uz access was unavailable on 2026-12-25 (connection closed without HTTP response; no indexed catalogue found), so historical coverage/export schemas remain unverified. Release manifest records probe status; bulletin acquisition remains production source. Next: B06 freshness monitoring. |
| B06 | Deployed and verified | Centralized indicator registry generated from the exact release snapshot: 54 indicators (51 published catalogue, 1 pinned remittance research input, 2 derived with explicit dependencies), multilingual names reused from dashboard dictionary (58 uz/ru name slots explicitly missing for review/derived indicators, not invented), source/frequency/unit/definition/expected lag/latest observation/retrieval/coverage/revision policy/validation status per indicator. Source-specific operational thresholds (labelled not official CBU deadlines): daily business-day age, monthly bulletin/remittance month age, quarterly completed-quarters-behind, policy interval end. Sparse review fields absent from latest edition are awaiting publication, not delayed/discontinued. Registry in snapshot, summary in release manifest, status/latest shown in dashboard catalogue, public monitor validates completeness. Next: B07. |
| B07 | Deployed and verified | Atomic staged release packages (verify-then-rename, existing output never overwritten), release ID + previous-release chain (ID/time/schema/snapshot SHA-256/coverage) + bounded revision log in snapshot audit and manifest, schema/coverage/key regression rejection, immutable content-addressed source storage with hash-reverified reuse, structured redacted failure diagnostics, recovery CLI + runbook (`docs/RECOVERY.md`). Simulated corrupt/missing/empty/hash-mismatch candidates and failed source update preserve last-known-good. Pages deploy remains a separate step from the atomic public-data commit (monitor detects mismatch). Next: B08. |
| B08 | Deployed and verified | Daily definitions verified against original CBU pages, UZONIA methodology (decision 18/1, 2025-07-25), reserve-requirements page and quarterly reviews: turnover buckets are flows, correspondent/deviation/absorption/provision outstanding stocks, bn UZS (unit unlabelled on pages, verified by magnitude), national currency only. Machine-readable records (`daily_definitions.py`) in registry `definition_verification`; stock/flow/currency/unit combination guard; manifest blank/duplicate audit. No numeric zeros in any daily export; blank stays missing. 8 identical deposit/REPO rows suspect unresolved; 9 deviation-equals-balance days quarantined; blank provision (379/731 days) blocks structural identity, P under review. Next: B09. |
| B09 | Deployed and verified | Structural liquidity identity L(t)=C(t)-R(t)+A(t)-P(t) per CBU Review 2026 Q2 p.4 (official URL corrected: supplied link 404, archive copy verified). Pure function rejects turnover/mismatched dates/incompatible units/currencies; R derived as C-(C-R), deviation-equals-balance quarantined; missing/quarantined/under-review inputs unavailable, never zero. Sparse daily series in snapshot/manifest/registry (under review)/liquidity view/catalogue/CSV, uz/en/ru. Genuine check: 352 numeric of 740 attempted days, 379 blank-provision, 9 quarantined; latest available 2026-12-21, 109.719 trln UZS. Conditional proxy remains experimental/uncertified. Next: B10 quarterly benchmark reconciliation. |
| B10 | Deployed and verified | Quarterly benchmark reconciliation (`benchmark_reconciliation.py`): certified/conditional/component/calendar carry-forward/weekday-denominator means vs official review averages 2025Q1–2026Q3 under pre-stated criteria (reconciled ≤0.05 trln, close ≤max(0.15, 0.5%), certified <90% coverage unavailable). Calendar carry-forward conditional reconciles 5/7 quarters within rounding (provisional), 2025Q1 close (−0.064), 2026Q2 unresolved (+0.595; 8 quarantined rows). Blank provision likely near zero but semantics unchanged. Snapshot/manifest/liquidity table/CSV uz/en/ru. Sprint 2 gate passed. Next: B11 autonomous factor database. |
| B11 | Deployed and verified | Autonomous factor database (`autonomous_factors.py`): 29 factors classified observed contribution (6) / gross flow (3) / unsigned volume (1) / stock (5) / valuation stock not flow (2) / labelled proxy (1) / reserve parameter (3) / unavailable (8); only CBU-stated contributions carry a signed contribution. Quarterly review factors 2025Q1–2026Q3 (issuance and budget-organization deposits extraction added; gold/FX 2025Q1–Q2 only), monthly bulletin table 2.1/3.3 stocks 2020-01–2026-07 (79 each, identity-checked), reserve-ratio schedule checked against live CBU page. Snapshot/manifest/registry/dashboard drivers table+CSV/catalogue uz/en/ru. Genuine check 623 observations; full suite 104 tests. Next: B12 liquidity-change decomposition. |
| B12 | Deployed and verified | Liquidity change decomposition (`liquidity_decomposition.py`): dL = dC − dR + dA − dP in three separate layers — quarterly-average identity change dL = d(C−R) + d(A−P) with published residual (2026Q3 +0.3 official inconsistency unresolved; 2026Q1 excess unpublished), partial autonomous signed-flow account (budget total + cash + securities net impact only; budget components memo, double-count/class/duplicate guards; signed FX/gold-net unavailable every quarter; identified/residual/completeness published), exact certified daily endpoint decompositions. Snapshot/manifest/registry (87)/liquidity waterfall+selector/tables/CSV uz/en/ru. Genuine check on live snapshot; full suite 108 tests. Next: B13 institutional structural-break registry. |
| B13 | Deployed and verified | Institutional structural-break registry (`structural_breaks.py`): 19 records (17 realised, 1 scheduled, 1 unresolved) across FX regime, monetary framework, policy rate, corridor, benchmark, reserve requirements, banking reform, instruments, statistical publication; announcement vs effective dates, explicit day/month/year/period/unknown precision, uz/en/ru titles/descriptions, affected registry IDs, mechanism/direction, official cbu.uz/lex.uz source URL+SHA-256+retrieval, verification status, dummy/sample-split/annotation-only flags. Snapshot/manifest/registry (`structural_break_ids` per indicator)/toggleable chart annotations/timeline table+CSV uz/en/ru. Corridor introduction date unresolved; reserve-base expansion to 2030 scheduled, never realised. Full suite 114 tests. Next: B14 reproducible automated commentary. |
| B14 | Deployed and verified | Reproducible automated commentary (`commentary.py`): 13 structured claims from snapshot facts only — observed 6, accounting 4, association 1, interpretation 1, unavailable 1 — central uz/en/ru templates (Uzbek Cyrillic/alternate-Latin generated by dashboard), localised numbers/dates, input-snapshot hash + commentary hash, residuals/completeness published, causal association and forecast language rejected, stale-as-current rejected, validation recomputes every claim. Snapshot/manifest/Reports panel/TXT-CSV-JSON downloads. Genuine live-snapshot audit 2026-12-25 (13 items, as of 2026-12-24, latest quarter 2026-Q3); Sprint 3 gate targeted tests passed, full suite 120 tests. Next: B15 analytical homepage hierarchy. |
| B15 | Deployed and verified | Analytical homepage hierarchy in the existing 7-tab design (`dashboard/index.html` `renderHome`/`homeText`): current conditions (UZONIA, policy rate, spread), structural liquidity (certified daily L with coverage/unavailable latest date, official quarterly benchmark with change and reconciliation status, excess C−R), momentum/funding pressure (certified ΔL pair, UZONIA 30-observation change, reported-cell turnover sum labelled lower bound vs previous-20-day median, top-3 concentration), policy stance (reserve ratios NC/FX, averaging ratio, absorption/provision stocks, corridor bounds unavailable), drivers (identified autonomous, residual, completeness, partial-account note), history table of official quarterly averages, outlook explicitly unavailable (no validated forecast), data quality (registry status counts, daily coverage, sample checks, snapshot date). Every KPI carries date/period, unit, freshness status and source link where published; unavailable shown as unavailable, never zero. Generic KPI row hidden on Home to avoid duplication; centred section titles, one-line nav, uz/en/ru plus generated Uzbek Cyrillic/alternate-Latin. Full suite 122 tests. Next: B16 interactive contribution waterfall. |
| B16 | Deployed and verified | Interactive contribution waterfall: cumulative SVG bridge (start, floating signed steps, connectors, hatched residual, end) for quarterly identity, autonomous flow account and certified daily endpoints with custom certified-date selectors; unavailable steps are dashed placeholders breaking the bridge, never zero; memo unavailable channels, completeness/residual/status/source-method visible; focusable bars, accessible table, selected-waterfall CSV/PNG, uz/en/ru+scripts, mobile panel scroll. Snapshot schema 2 waterfall model validated by recomputation and public monitor. Also fixed a pre-existing undefined global `link()` that crashed the liquidity circulation view at the reconciliation table with genuine data. Next: B17 historical liquidity regimes. |
| B17 | Deployed and verified | Historical liquidity regimes (`liquidity_regimes.py`): LiquidityWatch descriptive rule-based classification, explicitly not an official CBU assessment or latent-state estimate. Deficit / near-balanced (|L| ≤ 2 trln UZS) / surplus split by accounting composition (absorption-led, excess-led, offsetting); monthly available-day means classified only with ≥10 certified days and ≥50% coverage, official quarterly averages separately, funding-pressure flags as overlays, sensitivity to 0/1/2/5 trln bands published. Genuine sample: daily 352 certified (absorption-led 259, near-balanced 32, offsetting 31, excess-led 30); monthly 17 eligible (absorption-led 15, excess-led 2024-04–05), no monthly regime after 2025-07 (coverage collapse); quarterly absorption-led 6/7, 2026-Q1 composition unavailable. Snapshot/manifest/registry (88)/home card/liquidity panel+CSV/catalogue/methodology uz/en/ru+scripts. Full suite 128 tests. Next: B18 indicator comparisons. |
| B18 | Deployed and verified | Indicator comparisons (`comparisons.py`): matched-date descriptive comparison of 2–4 validated series within one frequency only (66 available in the 2026-12-25 snapshot: daily 25 incl. structural L/UZONIA/policy/spread/reserve parameters/turnover buckets, monthly 12 incl. monetary base/cash/government balances/reserves/valuation stocks/remittances/policy calendar mean, quarterly 29 review indicators + concentration; quarterly factors not duplicated). Exact-date/month/quarter intersection, no interpolation/forward-fill except definitionally effective policy/reserve steps, blank never zero, stock/flow classes labelled with mixing caution, units unconverted. Transforms level (single axis, same units only, no dual axes) / index100 (positive base only) / z-score (population sd) / standardised min–max on the matched sample with formulas; Pearson+Spearman association with matched n and coverage, not computed below n=8 (quarterly n=7 shows no coefficient), never causal; toggleable B13 break annotations with precision list; accessible matched table, matched CSV + chart CSV/PNG. Corridor bounds, inflation, FX rate, total deposits/loans, M1/M2, signed FX and gross spending explicitly unavailable with trilingual reasons. Snapshot/manifest/registry (89)/monitor/Research panel/methodology uz/en/ru+scripts. Genuine defaults: daily L/UZONIA/policy n=352, monthly base/cash/remittances n=79, quarterly n=7. Full suite 135 tests. Next: B19. |
| B19 | Deployed and verified | Multilingual explanations: central dictionary `liquiditywatch/i18n.py` (all 29 review-indicator names incl. concentration, derived names, measure-type labels, unavailable names/reasons, `uz_script` converter, `audit_names`); registry and comparisons import from it, so the 58 uz/ru name slots missing at B06 are filled (`names_missing` 0). Frontend dictionaries registered in one `I18N` object generating Uzbek Cyrillic/latest Latin (ö, ğ, ş, ç) from base Uzbek; script fixes: formula symbols/proper names stay Latin in Cyrillic (no mixed-alphabet L = C − R + A − P), MB → МБ, all-caps preserved, cbu.uz intact, reconciliation/decomposition status labels convert script instead of falling back to old Latin, stock/flow parentheticals removed. Catalogue review labels from registry names in the selected language (were English slugs), localised unit labels, localised catalogue search. Dictionary parity audit: 18 frontend dictionaries uz/en/ru equal shape; no old-digraph leftovers in latest Latin except proper names. Full suite 146 tests; browser smoke passed locally; rendered audit desktop 1440px + mobile 390px, all tabs × uz-Cyrl/uz-Latn/en/ru: nav one line, no overflow, no [object Object]/undefined/NaN, no duplicated visible headings, catalogue labels/search verified per language. Implemented locally 2026-12-25 night; deployed 2026-12-26 via PR #38. Native review pending for 5 flagged terms (docs/I18N.md). Next: B20. |
| B20 | Deployed and verified | Downloads/codebooks: unified download centre in Data & methodology → catalogue generating tidy observation CSVs by frequency (daily/monthly/quarterly/interval; indicator_id, period, period_end, value, quality_flag, source_id), codebook (all registry indicators: uz/en/ru names, unit, measure type, definition, publisher/source/adapter, expected lag, latest observation/retrieval, coverage, revision policy, validation/freshness, dependencies, break ids), deduplicated sources with page/SHA where recorded, bounded revisions vs previous release, quality table, manifest JSON (release id, counts, revision summary, per-file bytes/SHA-256/rows, citation), methodology/citation text, Excel workbook (README/codebook/daily/monthly/quarterly/interval/sources/revisions/quality) and full ZIP bundle. Missing blank+flagged, never zero; source/unit/definition once in codebook, not per row; derived spread/implied target materialised on matched dates. `liquiditywatch/downloads.py` reference implementation + CLI, byte-reproducible (sorted rows, fixed zip timestamps, zip-normalised Excel), `validate_bundle` recomputes counts/values/hashes; release audit downloads summary checked by release validation and public monitor. Release package stays four files (workflows copy a fixed list), so generation is client-side. Full suite 151 tests; browser smoke download centre all languages + codebook/bundle/Excel downloads verified. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B21. |
| B21 | Deployed and verified | Mobile/performance/accessibility: measured before (pre-B20) vs after (B20+B21) in local Chromium, genuine-scale fixture — template 245,854→268,054 bytes (gzip 77,902→85,354, growth is B20 download centre), rendered 487,071→509,271 (gzip 121,536→128,717), snapshot unchanged 231,295 (gzip 42,316), load median 386.5→368.7 ms (incl. 300 ms harness wait), home DOM 287→288, methodology 306→368, sub-36px targets 17→7 checkboxes inside 40px labels (buttons/selects/links 0), zero overflow at 320/390/768px in uz-Cyrl/uz-Latn/en/ru, nav one line at 768px, scrollable tablist below. Optimisations: lazy tab panels (existing), bundle generated on click, pixel-bucket chart downsampling preserving extremes/null breaks with full hover/keyboard geometry, cached Date.parse, width-only resize re-render, content-visibility; cache headers not controllable on GitHub Pages (documented). Accessibility: localised skip link, main landmark, roving-tabindex Arrow/Home/End nav with focus restore, visible focus, ≥40px controls, th scope, aria-live waterfall detail, labelled keyboard charts, contrast ≥4.57:1, reduced-motion. Sprint 4 gate: targeted B15–B21 tests, full suite, browser smoke and rendered screenshots passed locally. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B22. |
| B22 | Deployed and verified | Forecast feasibility (`forecast_feasibility.py`): 32 candidate targets × horizons (daily 7/30/90 calendar days ≈5/21/63 observations, monthly 1/3/6, quarterly 1/2/4) judged under criteria stated before results (min train 250/36/12, preliminary origins 100/24/12, missing ≤20%, recent coverage ≥80%, current-origin age, definition/regime breaks, two seasonal cycles, excluded policy/valuation/proxy targets, pseudo-real-time basis with no vintage archive). Diagnostics: coverage/missing/recent/age, distribution, autocorrelations, pure-Python ADF (constant, BIC lag, asymptotic critical values; gap-free only), DOW/month eta-squared, month/quarter-end effects, B13 break segments, publication/leakage risks; reserve-maintenance/fiscal/policy-meeting calendars and FX signed series recorded unavailable. Genuine 2026-12-25 snapshot: 96 decisions = 6 go-research (correspondent/UZONIA/spread at 7/30d), 42 conditional, 42 no-go, 6 not-a-target; certified daily L no-go all horizons (352/740, 52.4% missing, 9.5% recent), quarterly no-go at 7 quarters, monthly bulletin stocks historical-only (end 2026-07). No forecast published; published forecast no-go until B25/B26. Snapshot/manifest/registry (90)/monitor/home outlook/Research panel+CSV/methodology uz/en/ru+scripts. Full suite 157 tests; browser smoke passed locally. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B23. |
| B23 | Deployed and verified | Forecast benchmarks (`forecast_benchmarks.py`): pure training-window functions — last, mean, moving average (20/6/4), seasonal naive (5/12/4, missing lag unavailable), drift, damped drift (phi 0.9), SES (alpha by one-step SSE inside training only), AR(1) (explosive root unavailable); parameters fixed in advance, statsmodels not added. Preliminary expanding-window rolling diagnostics (min train 250/36/12, daily origin stride 5, exact B22 steps, missing targets skipped, per-row origin counts, lowest-MAE only among full-sample methods) with MAE/RMSE/MASE (seasonal-naive denominator)/bias/directional accuracy; pseudo-real-time on final data, not B25. Genuine 2026-12-25: 16 targets evaluated / 16 excluded, 384 rows; UZONIA/spread 186 origins (7d lowest moving average MAE 0.199/0.182pp), components/turnover ~84, monthly stocks 38, historical 73, remittances 52; moving average lowest for correspondent/deviation/repo, drift-dominated absorption/reserve target with MASE >>1 at 90d. No current-origin future values published. Snapshot/manifest/registry (91)/monitor/Research panel+CSV/methodology uz/en/ru+scripts. Full suite 164 tests; browser smoke passed locally. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B24. |
| B24 | Deployed and verified | Forecast models (`forecast_models.py`): ARIMA(p,d,0)/seasonal-AR by BIC, direct ridge ARDL/dynamic regression with lagged origin-known predictors + origin calendar + B13 dummy-usable break dummies, VAR(1) in differences with BVAR-style ridge shrinkage for complete systems only (daily correspondent/absorption/deviation/UZONIA; monthly base/currency/government/required-reserve), Kalman local linear trend, damped Holt ETS — pure Python, statsmodels not added, selection inside each training window only; nonlinear ML rejected (small samples with breaks, no OOS justification), ARDL rejected for remittances (no validated predictor), VAR rejected outside systems. B22 no-go targets (daily L/provision, quarterly) not modelled. Genuine 2026-12-25: 16 targets modelled / 16 excluded, 87/96 specifications estimated; correspondent ARIMA(1,0), UZONIA (2,0), spread (3,0), absorption/implied (1,1). No current-origin future values published; selection vs benchmarks is B25. Snapshot/manifest/registry (92)/monitor/Research panel+CSV/methodology uz/en/ru+scripts. Full suite 170 tests; browser smoke passed locally. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B25. |
| B25 | Deployed and verified | Rolling-origin backtest (`forecast_backtest.py`): chronological expanding window (daily stride 5, monthly 1; min train 250/36; exact B22 steps; missing actuals skipped), benchmarks refit every origin, advanced models every 8 daily/3 monthly origins, monthly predictor embargo 1 month, conformal 50/80/95% intervals from past errors known by each origin only (min 30), MAE/RMSE/MASE/bias/directional/coverage/width, Diebold-Mariano (Newey-West) + block-bootstrap MAE-ratio CI vs champion benchmark, half-sample and break-split stability; pre-stated selection rule (MAE ratio ≤0.97, RMSE ≤1.02, DM p<0.10 or bootstrap CI<1, halves ≤1.05, n≥30) else benchmark retained; pseudo-real-time final data, no vintages; future-perturbation leakage tested. Genuine 2026-12-25: 16 targets, 672 rows, benchmark retained 44/48, complex selected 4 (absorption 7d ARDL 0.864; currency 1m/3m SARIMA 0.596/0.578; weighted rate 3m ARIMA 0.933 — all conditional/research-only); all 6 go-research cells (correspondent/UZONIA/spread 7/30d) retain moving-average/SES champions, eligible for B26 with 80% coverage 71.8–84.0%. No current-origin future values published. Snapshot/manifest/registry (93)/monitor/Research panel+CSV/methodology uz/en/ru+scripts. Full suite 177 tests; browser smoke passed locally. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B26. |
| B26 | Deployed and verified | Forecast publication (`forecast_publication.py`): model projection (not official) for B25-eligible cells only — correspondent/UZONIA/spread 7/30d, benchmark retained (moving average/SES); conformal 50/80/95% bands from past rolling-origin errors known by origin; origin 2026-12-24, estimated targets 2026-12-31/2027-01-22 (5/21 published observations, Mon-Fri estimate, holidays shift); central correspondent 24,744.7 bn UZS (last 46,009 year-end spike), UZONIA 13.749/13.739%, spread -0.251/-0.261pp; 80% coverage 71.8-84.0%. Conditional complex selections (4) research-only/suppressed; daily L/provision/quarterly unavailable (9 no-go listed). Pre-stated suppression: stale origin >7d, <30 past errors, coverage/width/recent-deterioration rules. Snapshot/manifest/registry (94)/monitor/home outlook cards/Research chart+table+CSV/methodology uz/en/ru+scripts. Full suite 183 tests; genuine validate+monitor+render desktop/mobile, no overflow/errors. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B27. |
| B27 | Deployed and verified | Scenario simulator (`scenario_simulator.py`): accounting simulation, not econometric prediction/causal estimate, on latest certified identity 2026-12-21 (C 22.618, R 22.324, A 109.536, P 0.111, L 109.719 tn UZS). Fiscal/TSA, FX/gold, cash move L one-for-one; absorption/provision reshuffle net-zero (waterfall gross steps); reserve-ratio ΔR only from labelled user-assumed base (missing base = partial flag, ΔR excluded); policy/UZONIA via user-assumed pass-through. Presets: fiscal +10tn ΔL+10, cash +5 ΔL-5, FX/gold +10 ΔL+10, absorption/provision +10 ΔL0, reserve NC 4→5% assumed base 400tn ΔL-4, policy +1pp passthrough 0.8 UZONIA 14.542%. Bounded sliders/inputs, infeasible flags, waterfall/table/CSV/PNG uz/en/ru+scripts. Snapshot/manifest/registry (95)/monitor/Research panel/methodology. Full suite 190 tests; genuine validate+monitor+render desktop/mobile. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B28. |
| B28 | Deployed and verified | Forecast operations (`forecast_operations.py`): refresh through existing release route (no workflow edits; separate schedule would need owner workflow change); benchmarks refit each origin, full B25 selection reruns each release, complex replaces benchmark only via pre-stated rule. Append-only vintages (hash, superseded, cap 365 recorded), realised-error monitoring vs actual step-th observation, degradation rules (last 20 matured, min 10: 80% coverage <50% or MAE >2x backtest → suppress recommended), last-known-good labelled stale/suppressed never current. Genuine: vintage fc-36520a8f8c80178b, 6 published, 0 matured, 0 degraded; degradation simulation (UZONIA +5pp past vintages) flags 2 cells. Snapshot/manifest/registry (96)/monitor/Research panel+CSV/methodology uz/en/ru+scripts. Sprint 5 gate: full suite 195 tests, browser smoke passed, genuine validate+monitor+render desktop/mobile. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B29. |
| B29 | Deployed and verified | Unit coverage audit + download-security hardening: stdlib `sys.monitoring` line coverage (`coverage_audit.py`, no new dep) 204 tests, 8,624/10,961 lines = 78.7% (79.5% excl. verify_live/coverage CLI; lowest public_monitor 25.9%, release 34.1% — CLI/orchestration covered end-to-end in B31; analytical modules 85–98%). Acquire/history fetch boundary: exact official HTTPS host (SSRF lookalikes/credentials/ports/fragments rejected), redirect+final URL revalidated, bounded size (declared+actual, oversized raises never truncates), payload-type validation (XLSX workbook ZIP/PDF/HTML/JSON; HTML-as-workbook quarantined), jittered exponential backoff honouring capped Retry-After, retry 408/425/429/5xx only. Deterministic fuzz (garbage never parses) + property tests (identity 200 random sets, transforms, benchmarks finite-or-unavailable, business days, timezones). Docs TESTING.md. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B30. |
| B30 | Deployed and verified | Regression suite: golden SHA-256 hashes for 11 deterministic download-bundle text members (fixture-pinned), ZIP reopen byte-equality, manifest inventory hash/byte verification, citation accuracy (release ID/date/publisher/derived label), legacy pre-B15 minimal snapshot still renders with missing=null, revision-log golden counts, structural-break citations all official cbu.uz/lex.uz with SHA-256 + trilingual titles, template panel/language/no-dual-axis/no-placeholder checks. Browser smoke extended with B30 matrix: 320/390/768px × en/ru/uz-Cyrl/uz-Latn × all tabs, zero horizontal overflow, no `[object Object]`. Defect fixed: Excel bundle was not byte-reproducible across seconds (openpyxl rewrites dcterms:modified on save) — core.xml dates normalised to release stamp, bundle now byte-identical across builds. Full suite 210 tests + browser smoke passed. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B31. |
| B31 | Deployed and verified | End-to-end genuine run (local temp root, production read-only): live B18 baseline `lw-2c94f07638f0c028d0b4` → full release build 4m10s exit 0 → candidate `lw-afc694a163d1524de9a7`, chain anchored, revision log all-zero, sample 50/50, daily through 2026-12-24 (UZONIA 1,240 dates), bulletin discovery 36 editions H1 2026 workbook `e12226c7…` unchanged, history 114 months/342 cells 0 conflicts, reviews 7 editions/154 obs, CBUSS unavailable fallback preserved, registry 96 names_missing 0, downloads 20,238 obs. New `e2e_audit.py` stages passed 26.4s (verify/monitor/recompute 22.8s/downloads build+reopen). Candidate frontend rendered Chromium desktop/mobile all languages, overflow 0, no page errors, screenshots inspected. Simulated failures: tamper/wrong-baseline/incomplete package rejected. Docs E2E.md. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B32. |
| B32 | Deployed and verified | Resilience chaos matrix (`test_b32_chaos.py`, production byte-identical asserted after every case): timeout/DNS/reset/429/5xx exhaust bounded jittered retries then fail closed, transient-then-success recovers, truncated/HTML-as-XLSX/PDF-as-XLSX/empty candidates quarantined, duplicate-conflict/future rows quarantined never averaged, partial deploy leaves no candidate/residue, diagnostics redacted+bounded. Defect fixed: `Authorization: Bearer <token>` leaked through failure_diagnostic (regex consumed 'Bearer' as the value) — now redacted. Stale/future/partial-deploy/shrink cases covered by monitor+release suites; runbook failure matrix in RECOVERY.md; separate alert channel needs owner workflow change (documented). Full suite 219 tests. Deployed 2026-12-26 via PR #38 (merge 19b0c57), release lw-39b4fc77fccc1107ab46. Next: B33. |
| B33 | Deployed and verified | Independent live verification (not Actions status): live B18 release `lw-2c94f07638f0c028d0b4` hashes verified (snapshot `ec981044…`, index `9ebbfc50…`), monitor check passes, daily through 2026-12-24, sample 50/50; every live series point identical to fresh genuine CBU rebuild (0 differing, revision log zero); spot UZONIA 13.7419%, policy 14%, correspondent 46,009bn, absorption 89,413bn, provision blank not zero; live render Chromium all languages/mobile overflow 0/no errors; live download bundle validates (20,145 obs); live publishes no forecast (outlook unavailable), candidate labels model-projection-not-official. Finding: live registry names_missing 62 pre-B19, fixed in local stack (96/0) pending push approval. Docs LIVE_VERIFICATION.md. Next: B34. |
| B34 | Deployed and verified | Final certification pack (`docs/CERTIFICATION.md`): B01–B18 deployed/verified live; B19–B33 local stack `feat/b19-i18n` (53 files, +9,088/−270 vs B18 base), 219 tests, browser matrix, coverage 78.7%, genuine candidate `lw-afc694a163d1524de9a7`; limitations and maintenance documented; exact deploy procedure (push→PR→checks→merge→release run→live hash/e2e/render verification→progress PR). Deployment itself NOT done — needs Sobir's GitHub approval cards; live site remains B18. Next: Sobir approves push. |

### B01–B02 increment record

- Modified: `liquiditywatch/bulletin_discovery.py`, `liquiditywatch/history.py`,
  `liquiditywatch/release.py`, `liquiditywatch/monthly_audit.py`,
  `tests/test_bulletin_discovery.py`, `tests/test_monthly_audit.py`, `README.md`,
  `PROJECT_PROGRESS.md`.
- Base commit: `1516cfabf5f9f26e907ea9870dba5c13fd1cbf10`; implementation
  commits `9ea3cca0680a04eb98fb5007e3956ac030617799` and
  `e4a2e94d6ac9bb66235fa9770792168301d2c66f`; PR #6 merged as
  `174c7da916d741dd14ea5747feeaf6c80b2aed42`. Release persisted public-data
  `c4a9852d2374f3b803b5d630cd1a669dfd6e4622` (generated 2026-12-25T05:14:40Z,
  daily through 2026-12-24, 50/50 samples, bulletin_discovery unchanged,
  36 editions) and the live homepage showed 2026-12-24 data. GitHub
  historical-sample job timed out/cancelled at 15 minutes; the same audit
  passed locally against live CBU (50/50, 92s).
- Tests: targeted discovery/history/bulletin/release suite passed; full unit
  suite passed (42 tests). Genuine official-source check on 2026-12-25 found
  36 editions, latest first half of 2026, one validated workbook,
  SHA-256 `e12226c73e0968d0c47246028bb6ecc656465526fb5f773c185b3ebfc83761e6`.
- Limitations: discovery currently validates table 4.1.1 only; other bulletin
  tables remain for later milestones. The separate daily discovery workflow
  cannot be changed through the Muse GitHub App's current permissions.
- Next actionable task: B03 (below), then B04.

### B03 increment record

- Modified: `liquiditywatch/history_reconcile.py` (new), `liquiditywatch/db.py`,
  `liquiditywatch/bulletin.py`, `liquiditywatch/history.py`,
  `liquiditywatch/dashboard.py`, `tests/test_history_reconcile.py` (new),
  `PROJECT_PROGRESS.md`.
- Base commit: `174c7da916d741dd14ea5747feeaf6c80b2aed42` (B01–B02 merge);
  PR #7 merged as `799d8114a694880633ac1bbece58dd91b2d90c48`.
- Tests: targeted reconciliation/history/bulletin/dashboard/db/release/
  discovery suite passed (23 tests); full unit suite passed (49 tests).
  Genuine official-source import on 2026-12-25 (PDF editions 2018–2023 plus
  discovered H1 2026 workbook): 114 months, 342 current cells, 630 preserved
  revision rows (342 accepted_new, 177 unchanged_confirmed, 111
  rounding_compatible, 0 conflicts); workbook reconciliation 33 unchanged +
  111 rounding-compatible = 144 overlap cells, 90 new cells, 108
  missing-preserved cells. Immediate rerun was idempotent (234/234 workbook
  cells already_recorded; revision/current counts unchanged).
- Limitations: publication_date is stored when known and is currently null
  for bulletin editions (reporting_end is always recorded); precedence
  applies to bulletin table 4.1.1 history, other historical tables arrive
  with later milestones. Daily scheduled discovery workflow still cannot be
  changed through the GitHub App.
- Next actionable task: ship and verify B03, then B04 quarterly report
  extraction.

### B04 increment record

- Modified: `liquiditywatch/liquidity_review.py` (new), `liquiditywatch/db.py`,
  `liquiditywatch/dashboard.py`, `liquiditywatch/release.py`,
  `dashboard/index.html`, `tests/test_liquidity_review.py` (new),
  `docs/SOURCE_REGISTRY_3.1.csv`, `docs/STRUCTURAL_LIQUIDITY_METHOD.md`,
  `README.md`, `PROJECT_PROGRESS.md`.
- Base commit: `799d8114a694880633ac1bbece58dd91b2d90c48` (B03 merge);
  implementation commit `4b9552504b9c8140b32dc570ecda7e54910c3f1b`; PR #8 merged as `7cbab8f9b31f1f1763e12f0d95d0c271f44c8280`. Main release generated 2026-12-25T05:54:48Z; live snapshot verified with 141 quarterly-review observations (2025Q1–2026Q3), manifest liquidity_reviews status validated, daily data through 2026-12-24, homepage HTTP 200.
- Genuine official-source check on 2026-12-25: archive
  https://cbu.uz/en/monetary-policy/publications/money-market/ listed seven
  English full reviews, 2025Q1–2026Q3; all downloaded through the existing
  robots/security fetcher, 141 observations accepted, 0 quarantined, 0 required
  fields missing, arithmetic identities passed where inputs were stated, and an
  immediate rerun was idempotent. Structural-liquidity benchmarks reverified
  from originals: 2026Q1 55.4 trillion UZS (p.5), 2026Q2 74.4 (p.4), 2026Q3
  87.3 (p.4), all quarterly-average stocks. Concentration extraction matched
  the existing reviewed CSV for every quarter.
- Unavailable examples (not zero): correspondent balances before 2026Q2 and
  excess liquidity in 2026Q1 are not stated in extractable quarterly form;
  gold purchases/FX intervention volumes are stated only in 2025Q1–Q2;
  2026Q3 budget components and borrowing HHI are sign/range-ambiguous in the
  narrative and remain unavailable.
- Limitations: extraction is pattern-based over narrative PDFs, so a future
  wording change can make a field unavailable (recorded, not filled); only the
  English full reviews on the official archive are processed; monthly-only
  values are never promoted to quarterly measures.
- Next actionable task: B05 CBUSS compatibility.

### B05 increment record

- Modified: `liquiditywatch/cbuss.py` (new), `liquiditywatch/release.py`,
  `tests/test_cbuss.py` (new), `docs/SOURCE_REGISTRY_3.1.csv`,
  `docs/DATA_INVENTORY_3.1.csv`, `docs/DATA_REFRESH_POLICY.md`, `README.md`,
  `PROJECT_PROGRESS.md`.
- Base commit: `96533995fbcf7de2b9e977c6a05bdaa3e330287d` (B04 progress merge);
  implementation/merge SHAs recorded after shipping.
- Official evidence checked 2026-12-25:
  https://cbu.uz/en/press_center/releases/5096992/ states CBUSS launched in
  September 2026, presents statistical-bulletin data for macroeconomic and
  monetary indicators, Central Bank instruments, financial markets, credit
  institutions and payment systems; DataBank compares up to ten same-unit
  indicators; selected data download in Excel/CSV; publication calendar shows
  each table's next update; metadata covers definition, methodology, source
  and update frequency; monthly/quarterly indicators update at their own
  frequency. The announcement documents no public API or endpoint.
- Genuine direct-access check 2026-12-25: https://cbuss.uz/robots.txt and
  https://cbuss.uz/ closed the connection without an HTTP response from this
  environment; a site-restricted web search returned no indexed CBUSS pages.
  Therefore catalogue contents, historical coverage, calendar entries,
  metadata records and export schemas are **not directly verified**.
- Implementation: strict announced-origin/redirect validation, robots-first
  single-attempt probe, 10-second timeout, 1 MB cap, homepage parser for
  DataBank/calendar/metadata/download/auth/JS-shell signals, off-origin link
  quarantine, release-manifest compatibility report, and validation that
  CBUSS remains `not_integrated` with `cbu_bulletin_fallback` production
  source. No CBUSS observations are imported and no endpoint is invented.
- Tests: targeted CBUSS/release suite passed (11 tests); full unit suite passed (63 tests).
- Limitations/blocker: direct access unavailable from the checking
  environment; if GitHub release runners also cannot reach CBUSS, the probe
  will keep recording `unavailable` while production data remain bulletin-
  based. A future accessible catalogue requires shadow export validation
  (schema, units, dates, definitions and bulletin overlap) before any switch.
- Next actionable task: B06 indicator-specific freshness monitoring.

### B06 increment record

- Modified: `liquiditywatch/indicator_registry.py` (new),
  `liquiditywatch/release.py`, `liquiditywatch/public_monitor.py`,
  `dashboard/index.html`, `tests/test_indicator_registry.py` (new),
  `docs/DATA_REFRESH_POLICY.md`, `README.md`, `PROJECT_PROGRESS.md`.
- Base commit: `ed7049ada033e5b8d3dd25ff5b8f8af2b3de1ac4` (B05 merge);
  implementation commit `692fbd2e99d0ddb4c0c7b0d0b4841592f9bdbaba`;
  PR #11 merged as `6e2e9b7b8d3224494a530370fd6d540918ae8add`. Release
  persisted public-data `01df1afb7fbeb2b027ca6f5eef526fd4c1cc3095`
  (generated 2026-12-25T06:36:18Z); live monitor verified hash identity,
  54-indicator registry (44 current, 10 awaiting publication), daily through
  2026-12-24, monthly through 2026-06, concentration through 2026-Q3,
  50/50 samples.
- Registry contract: every published catalogue indicator (21 series, policy,
  2 concentration, 27 quarterly-review groups), the pinned remittance research
  input, and 2 derived indicators (UZONIA–policy spread, implied reserve
  averaging target) with explicit dependencies. Completeness validation rejects
  missing/phantom/duplicate entries and unknown statuses.
- Freshness rules (operational thresholds, not CBU deadlines): daily current
  ≤1 business day, awaiting ≤3; monthly bulletin current ≤4 months, awaiting
  ≤9; remittance current ≤3 months, awaiting ≤5; quarterly current when latest
  is the last completed quarter, awaiting one completed quarter behind;
  policy interval current while it covers the retrieval date. Source-unavailable
  overrides age while preserving the latest verified observation;
  under-review/discontinued only from explicit flags (none currently).
- Genuine live-snapshot check 2026-12-25: 54 indicators, 44 current,
  10 awaiting publication (3 monthly bulletin series through 2026-06 and
  7 sparse review fields), 0 delayed/source-unavailable. Daily through
  2026-12-24 current; quarterly through 2026-Q3 current.
- Tests: targeted registry/release/monitor/dashboard suite passed; full unit
  suite passed (70 tests). Dashboard JS syntax checked with the live-snapshot
  registry rendered.
- Limitations: review/derived indicator names exist only in English in the
  current catalogue; uz/ru are recorded missing rather than invented.
  Concentration and remittance retrieval timestamps are not recorded (null).
  Derived coverage observation counts are not materialized (dependencies and
  latest/first bounds are).
- Next actionable task: B07 historical revisions and recovery.

### B07 increment record

- Modified: `liquiditywatch/release_package.py` (new),
  `liquiditywatch/source_store.py` (new), `liquiditywatch/release.py`,
  `liquiditywatch/public_monitor.py`, source-write call sites in
  `acquire.py`, `bulletin.py`, `daily.py`, `history.py`, `ingest.py`,
  `liquidity_review.py`, `policy.py`, `policy_workbook.py`,
  `tests/test_release_package.py` (new), `tests/test_release.py`,
  `docs/RECOVERY.md` (new), `docs/DATA_REFRESH_POLICY.md`, `README.md`,
  `PROJECT_PROGRESS.md`.
- Base commit: `3499a74490452f14a22d93d9e2befaf91059ca7b` (B06 progress
  merge); implementation commit
  `27d4af7e9aa4e8d4c2805fe17006a9b8fa567844`, PR #13 merged as
  `e75fc94886f4fef5b4d3af50fb735c4217ba5e60`. Release persisted public-data
  `3375488d1e0b21dd930e8c37614c65bd29cc80d0` (generated
  2026-12-25T07:18:22Z, release_id `lw-de8209e43c7f359cb77d`); live
  manifest/snapshot/index hashes match persisted files, previous-release
  chain anchors the B06 snapshot SHA-256, revision log shows zero
  added/removed/revised values versus baseline, daily through 2026-12-24,
  50/50 samples, registry 54 (44 current/10 awaiting), public monitor
  passed against persisted manifest.
- Implementation: candidate packages are staged on the same filesystem,
  fsynced, verified (exact 4-file set, non-empty, JSON parses, SHA-256 of
  snapshot/index match manifest, audit/manifest agree, release chain and
  revision log consistent, examples bounded at 25) and renamed into place;
  an existing output is refused, never overwritten. Each release records a
  deterministic `release_id`, `previous_release` (ID, generated_at, schema,
  exact previous snapshot SHA-256, daily/monthly/quarterly endpoints) and a
  `revision_log` versus the baseline (observations added/removed, values
  revised/became missing/became available, quarterly-review and policy
  changes, concentration quarters added; ≤25 examples). Validation now
  rejects schema regression and any coverage shrink (first/last date,
  observation count, concentration quarters, quarterly-review keys, policy
  coverage, registry IDs). Raw source payloads use atomic
  content-addressed storage with hash-reverified reuse; a corrupt file at a
  hash path is refused, not reused. Build failures emit a bounded,
  credential-redacted structured diagnostic; persistence never runs, so
  production is preserved. Recovery: `release_package verify|promote`
  (promotion keeps a timestamped backup and restores on failure) plus
  `docs/RECOVERY.md` runbook.
- Failure simulations (tests): truncated snapshot, missing index, empty
  snapshot, hash mismatch and a mid-write source failure all leave the
  last-known-good package byte-identical with no staging residue; corrupt
  candidate promotion is refused; replaced package retained as backup.
- Sprint 1 gate: targeted acquisition/parser/reconciliation suite 60
  tests passed; full regression 77 tests passed; PR #13 checks all green
  (test x2, policy, sample, backfill, audit). Genuine official retrieval
  exercised by the main-branch release build (50/50 sampled CBU cells,
  bulletin discovery, quarterly reviews validated) before persistence;
  failed-update preservation demonstrated by the simulations above and by
  baseline-preserving discovery/review/CBUSS handling from B01–B05.
  Sprint 1 (B01–B07) gate passed.
- Limitations: GitHub Pages deployment is a separate step from the atomic
  `public-data` commit, so live can lag the verified branch after a deploy
  failure; the public monitor detects the hash mismatch and dashboard
  publication republishes the verified snapshot. Legacy snapshots predate
  the release chain; the monitor validates the chain when present.
- Next actionable task: B08 daily source definition verification.

### B08 increment record

- Modified: `liquiditywatch/daily_definitions.py` (new),
  `liquiditywatch/indicator_registry.py`, `liquiditywatch/diagnostics.py`,
  `dashboard/index.html` (catalogue definition-check fact, uz/en/ru),
  `tests/test_daily_definitions.py` (new), `docs/DAILY_DEFINITIONS.md`
  (new), `docs/SOURCE_REGISTRY_3.1.csv`, `docs/methodology.md`,
  `PROJECT_PROGRESS.md`. No values changed; no parser mapping was wrong.
- Verification (2026-12-25, originals): four daily pages; UZONIA
  methodology PDF (trimmed weighted overnight REPO rate since
  2025-08-01, deposit-based before, fallbacks, index base 2022-01-05,
  next-business-day 10:00 publication, correction only above 0.05 pp);
  reserve-requirements page (averaging mechanism/ratio, reserves formed
  only in national currency); quarterly reviews (identity footnote,
  trillion-UZS averages). Daily pages publish no unit label; bn UZS
  verified by magnitude (2026Q2 daily means correspondent 20.1,
  deviation 1.12, absorption 73.5 trln vs review 21 / 1.8 / 72.6–73).
- Genuine live audit: UZONIA 1,240 dates 2022-01-05–2026-12-24,
  deposits 738, REPO 734, aggregate liquidity 731 (2024-01-03–
  2026-12-24); 50/50 sampled cells matched display pages. Zero numeric
  zero cells in all 18 series. Term-UZONIA blanks are warm-up only
  (5/22/60/122). Identical positive deposit/REPO rows on 8 days
  (2025-06-24/25, 2025-08-20/21, 2026-02-26, 2026-06-11/18/23) flagged
  suspect, not corrected. Quarantines: 9 deviation-equals-balance days,
  REPO 2024-01-03/04 conflicts, one 16.01.1900 deposit row. Provision
  numeric 352/731 days (2026: 10), blank 379; blank never zero.
- Guards: registry daily entries must match verified definitions;
  `check_combination` refuses stock/flow, currency or unit mixing;
  surplus proxy flags `blank_provision_treated_as_zero`, uncertified.
  Identity inputs for B09: C usable, C−R usable with quarantined days,
  A usable, P under review (blank semantics).
- Tests: 7 new targeted tests; full suite 84 passed. PR #15 merged
  `fdeb09209ffb0dd1ba5ea69075ed95e0ede69974` (implementation
  `f5c673af2676297f71efccaafaed88de1b5dfd3b`; test x2 + browser green);
  release-guard PR #16 merged `fbb2d70a14c7d24c8c4d0b55db3c1618c0d32ef7`.
  Main release persisted public-data `a80a377`, release
  `lw-e0288435c1931f5ec104` generated 2026-12-25T07:56:23Z; live
  homepage/manifest/snapshot HTTP 200 with hashes matching manifest and
  persisted public-data byte-identically; live registry carries
  definition_verification (9 verified, 9 verified with blank semantics
  unresolved), manifest audit zero_cells=0, identical rows=8, provision
  numeric 352/blank 379; public monitor passed (daily through
  2026-12-24, 50/50 samples, registry 54).
- Limitations: blank semantics unresolved by CBU (no published
  convention); identical-row market attribution unprovable; averaging
  convention differences vs quarterly reviews remain for B10.
- Next actionable task: B09 structural liquidity identity.

### B09 increment record

- Modified: `liquiditywatch/structural_liquidity.py` (new),
  `liquiditywatch/release.py`, `liquiditywatch/indicator_registry.py`,
  `liquiditywatch/public_monitor.py`, `dashboard/index.html` (liquidity
  view node/chart/CSV, catalogue entry, methodology formula; uz/en/ru),
  `tests/test_structural_liquidity.py` (new), registry/dashboard tests,
  `docs/STRUCTURAL_LIQUIDITY_METHOD.md`, `docs/methodology.md`, `README.md`,
  `PROJECT_PROGRESS.md`. No workflow files touched.
- Formula evidence: CBU Money Market and Liquidity Review 2026 Q2, p.4
  footnote — total liquidity position = (national-currency correspondent
  balances − required-reserve averaging amount) + net monetary-policy
  operations (absorption − provision). The programme-supplied URL returned
  404; the archive/concentration-registry copy
  (`.../5ossg50gq05vq1ib1m2bqtijgz839ewp/MMLS_Q-II_ENG-_2_.pdf#page=4`)
  was verified directly on 2026-12-25 and the method doc corrected.
- Synthetic tests (trillion UZS): 25/20/80/5→80; 15/20/2/10→−13;
  20/20/5/5→0; P missing→unavailable; A=0/P=0→5. Turnover, mismatched
  dates, incompatible unit/currency, negative stocks rejected;
  quarantined/under-review inputs unavailable.
- Genuine CBU aggregate-liquidity check (2026-12-25): 731 published rows
  2024-01-03–2026-12-24 plus 9 quarantined deviation-equals-balance rows
  = 740 attempted days; 352 numeric, 379 blank-provision unavailable,
  9 quarantined. By year numeric/attempted: 2024 231/248, 2025 111/249,
  2026 10/243. Latest available 2026-12-21: deviation 0.294 + absorption
  109.536 − provision 0.111 = 109.719 trillion UZS. Registry grows to 55
  indicators; structural entry under review, dependencies explicit.
- Limitations: blank-provision semantics unresolved, so most 2026 days
  are unavailable and the series must not be read as continuous; daily
  averaging convention vs quarterly benchmarks remains B10; conditional
  quarterly proxy (blank-as-zero) stays experimental/uncertified.
- Next actionable task: B10 reconcile daily averages to official
  quarterly benchmarks (55.4/74.4/87.3 trillion UZS).
- Deployment verification: PR #18 merged
  `bfe0741bc8735eb8e394ba3bec517e00a1b23074` (implementation
  `a04e06b25593233c34f6c2516d96a7c649e96dd1`; test x2 + browser green).
  Main release `lw-5b2d63356429a26cdefb` generated 2026-12-25T08:51:36Z,
  persisted public-data `cb0b6f4`; live manifest identical to persisted,
  snapshot/index hashes match manifest, public monitor passed (daily
  through 2026-12-24, 50/50 samples, registry 55 with structural entry
  under review, structural 352 numeric/740 attempted, latest available
  2026-12-21 = 109.719 trillion UZS). Rendered live liquidity view
  checked: structural node shows unavailable on 2026-12-24 (blank
  provision) with sparse-series note. Full local suite 95 tests passed.

### B10 increment record

- Modified: `liquiditywatch/benchmark_reconciliation.py` (new),
  `liquiditywatch/release.py`, `liquiditywatch/public_monitor.py`,
  `dashboard/index.html` (liquidity reconciliation table + CSV, methodology
  formula; uz/en/ru, script variants generated),
  `tests/test_benchmark_reconciliation.py` (new), dashboard tests,
  `docs/STRUCTURAL_LIQUIDITY_METHOD.md`, `docs/methodology.md`, `README.md`,
  `PROJECT_PROGRESS.md`. No workflow files touched.
- Base commit: `521b38d1acfff2e4cf9316b4db170df97a7d36da` (B09 progress
  merge); implementation commit
  `88c1db6266038be42fe8f281e5c0fcd9a0bbf92d`; PR #20 merged as
  `eaaa178676d25cd0a94ada4c30b2f6b09f31f6db`.
- Criteria stated before judging: reconciled |difference| ≤ 0.05 trillion
  UZS (half official rounding), close ≤ max(0.15, 0.5% of benchmark),
  otherwise unresolved; certified mean below 90% of published days is
  unavailable for reconciliation. Conditional/carry-forward always
  provisional.
- Quarter table on the verified 2026-12-25 snapshot (official; calendar
  carry-forward conditional, difference, status; published days;
  quarantined; certified count): 2025Q1 20.6; 20.536, −0.064, close; 60;
  0; 54 (certified 20.219, −0.381, unresolved). 2025Q2 26.3; 26.334,
  +0.034, reconciled provisional; 61; 0; 22 unavailable. 2025Q3 21.4;
  21.357, −0.043, reconciled provisional; 64; 1; 29 unavailable. 2025Q4
  32.0; 31.951, −0.049, reconciled provisional; 63; 0; 6 unavailable.
  2026Q1 55.4; 55.427, +0.027, reconciled provisional; 59; 0; 1
  unavailable. 2026Q2 74.4; 74.995, +0.595, unresolved; 52; 8; 2
  unavailable (conditional published-day 74.567, +0.167, close). 2026Q3
  87.3; 87.265, −0.035, reconciled provisional; 64; 0; 1 unavailable.
- Conclusion: official averages are consistent with calendar-day
  averaging carrying the last published balance over non-publication
  days and blank provision near zero (implied blank provision under
  carry-forward −0.82 to +0.61 trillion, near zero in most quarters;
  negatives impossible for a stock, so residuals also reflect averaging
  details/revisions/definitions). Evidence only, not an official
  convention; blank stays missing in the identity. Published-day
  conditional differences −0.125..+0.307; weekday-denominator far off.
  Recorded official inconsistency: 2026Q1 review states net position and
  total liquidity both 55.4, implying zero excess vs daily deviation
  ≈1.5 trillion; not corrected.
- Sprint 2 gate: identity synthetic cases, missing/quarantine null
  propagation, coverage accounting and benchmark reconciliation tests
  pass; official/derived/provisional/unavailable distinguished in
  snapshot, manifest, dashboard and CSV. Full local suite 99 tests
  passed; dashboard JS syntax checked.
- Deployment verification: main release `lw-6229d0e19d05aae17eef`
  generated 2026-12-25T09:16:35Z, persisted public-data
  `3acf6839bcbf5b9d3c7207cb74214f5b0520c9b4`; snapshot/index hashes match
  manifest; public monitor passed against live Pages (daily through
  2026-12-24, 50/50 samples, registry 55, reconciliation 7 quarters:
  5 reconciled provisional, 1 close, 1 unresolved).
- Next actionable task: B11 autonomous factor database.

### B11 increment record

- Modified: `liquiditywatch/autonomous_factors.py` (new),
  `liquiditywatch/liquidity_review.py` (government-securities issuance
  and budget-organization term-deposit extraction; outstanding-stock
  wording), `liquiditywatch/release.py`,
  `liquiditywatch/indicator_registry.py`,
  `liquiditywatch/public_monitor.py`, `dashboard/index.html`
  (autonomous drivers table + CSV, catalogue factor entries; uz/en/ru
  with generated Uzbek script variants),
  `tests/test_autonomous_factors.py` (new),
  `tests/test_bulletin_discovery.py` (selected-workbook return),
  `docs/AUTONOMOUS_FACTORS.md` (new), source registry, data inventory,
  `README.md`, `PROJECT_PROGRESS.md`. No workflow files touched.
- Base commit: `e9805d98ac114e34c7632a2ffab79ccfd3aab07b` (B10 progress
  merge); implementation commit
  `7b3b344ae081f30077c07eb8940d23057a9e2bd5`; PR #22 (checks test +
  browser passed) merged as
  `99a9a90740bd61b1a257f88e594525dd7f7a3561`.
- Classification before use: observed contribution / gross flow /
  unsigned volume / stock / valuation stock not flow / labelled proxy /
  parameter / unavailable. Only observed contributions carry
  `signed_liquidity_contribution`; validation rejects a signed
  contribution on any stock, flow, volume, proxy or valuation series,
  observations on unavailable factors, quarterly values differing from
  review rows, gapped monthly coverage, schedule drift and coverage
  regression vs the previous release.
- Genuine source check 2026-12-25: latest bulletin workbook
  (SHA-256 `e12226c7…`) tables 2.1/3.3 parsed with accounting-identity
  checks, 553 monthly observations, 2020-01-01–2026-07-01; latest
  central-government balances at CBU 120.739, currency in circulation
  87.835, required-reserve balance 20.270, monetary base 116.092,
  monetary gold valuation 672.477, net foreign assets valuation
  764.484, proxy other liabilities to banks 76.656 trillion UZS.
  Reserve page validated current ratios from 2026-07-01 (national
  4%, foreign 7%, averaging 1.0); schedule foreign-currency ratio
  14 → 10.5 → 9.5 → 8.5 → 7 percent. Review extraction verified on
  all seven genuine PDFs: issuance 10.7/10.9/6.3/5/9.3/9.4/5.8,
  outstanding 38.1/45.1/46.7/—/—/55.2/56.6, budget-organization
  deposits —/—/5.7/6.3/8/14.8/— trillion UZS (2026Q3 value split
  across a page break, unavailable). Total 623 factor observations,
  35 signed-contribution observations.
- Unavailable, never zero: gross government spending/receipts, TSA /
  UFRD / agricultural-fund balances, gross redemption plus coupons,
  signed FX intervention flow, reserve-base inclusion schedule.
  Government expenditure is not assumed to create bank liquidity;
  only documented channels are recorded. Gold/NFA revaluation is not
  a flow.
- Tests: 5 new targeted (classes/signs, tamper, baseline preservation,
  reserve mismatch, extraction); full suite 104 passed; dashboard JS
  syntax checked; local render with genuine factor data inspected
  (registry 86 indicators).
- Deployment verification: main release `lw-d2d981ff9e6c6a647760`
  generated 2026-12-25T09:49:22Z, persisted public-data
  `11f9b156c781c53daa238466a241767d8e552bcc`; live index/snapshot
  hashes match manifest and persisted snapshot; public monitor passed
  against live Pages (daily through 2026-12-24, 50/50 samples,
  registry 86, autonomous factors 29 with 623 observations and 35
  signed contributions, 21 validated / 8 unavailable). Rendered-table
  verification rests on monitor/hash identity plus local render with
  genuine factor data; CI browser check passed on the PR.
- Next actionable task: B12 liquidity-change decomposition.

### B12 increment record

- Modified: `liquiditywatch/liquidity_decomposition.py` (new),
  `liquiditywatch/release.py`, `liquiditywatch/indicator_registry.py`
  (derived:liquidity_change_decomposition, registry 87),
  `liquiditywatch/public_monitor.py`, `dashboard/index.html`
  (waterfall with quarter selector, account/quarter/daily-endpoint
  tables, CSV, catalogue entry, methodology formula; uz/en/ru with
  generated Uzbek script variants),
  `tests/test_liquidity_decomposition.py` (new),
  `docs/LIQUIDITY_DECOMPOSITION.md` (new), data inventory, `README.md`,
  `PROJECT_PROGRESS.md`. No workflow files touched.
- Base commit: `5679872ef4101fcd33e639dc1a8240022664697b` (B11 progress
  merge). Local checkout reset to main after verifying the staged tree
  was identical to it; no unique work lost.
- Accounting: autonomous injections change L itself (except via dR);
  absorption/provision reshuffle between (C−R) and (A−P) and are not
  added to autonomous contributions. Budget components are memo only
  (total-minus-components 0.0 most quarters, +0.2 2025Q2, −0.5 2025Q4,
  +0.4 2026Q3); gross issuance, unsigned FX volume, gold purchases,
  stocks, valuation stocks and proxies are rejected from the signed
  account by guard tests.
- Genuine check 2026-12-25 against the live snapshot: quarterly
  identity dL 2025Q2 +5.7 (residual 0.0), Q3 −4.9 (−0.1), Q4 +10.6
  (+0.1), 2026Q1 +23.4 (excess unpublished), Q2 +19.0 (excess change
  unavailable), Q3 +12.9 = −0.8 + 13.4 with residual +0.3 official
  inconsistency unresolved. Identified autonomous flows / residual vs
  average change: 2025Q2 13.4/−7.7, Q3 9.0/−13.9, Q4 26.0/−15.4,
  2026Q1 18.687/+4.7, Q2 39.0/−20.0, Q3 10.6/+2.3 trillion UZS;
  completeness partial every quarter (signed FX/gold-net unavailable;
  securities net impact stated 2025Q2–2026Q1 only). Certified daily
  endpoint 2025-12-18→2026-12-21: dL +67.486 = dC +5.070, −dR −5.597,
  dA +68.024, −dP −0.011, residual 0.
- Tests: 4 new targeted (pure identity signs/residual, double-count
  and class guards, layers/residuals/completeness, tamper/regression);
  full suite 108 passed; dashboard JS syntax checked; release
  validation, registry rebuild (87 indicators) and public-monitor
  bundle check verified against the genuine live snapshot with the
  decomposition injected. Local Playwright unavailable; CI browser
  check pending on the PR.
- Deployment verification: PR #24 (implementation
  `4be9775412470678154b45e3c788efa9069ad9a7`, checks test + browser
  passed) merged as `5b83d560e4e3b48e25e54a996bbb67076df3f08d`; main
  release run 51767329977 succeeded, release
  `lw-d3221e8c21eec9e7b359` generated 2026-12-25T10:05:43Z. Live
  snapshot/index hashes match the manifest and persisted public-data;
  public monitor passed against live Pages (daily through 2026-12-24,
  50/50 samples, registry 87, decomposition 7 quarters, latest
  2026-Q3 dL +12.9, identity residual +0.3 unresolved, identified
  autonomous 10.6, residual vs average change +2.3, completeness
  2/3 named signed factors). Rendered-panel verification rests on
  monitor/hash identity, local genuine-data render and CI browser
  check, not a live screenshot.
- Next actionable task: B13 institutional structural-break registry.

### B13 increment record

- Modified: `liquiditywatch/structural_breaks.py` (new),
  `liquiditywatch/release.py`, `liquiditywatch/indicator_registry.py`
  (`structural_break_ids` per entry; registry stays 87),
  `liquiditywatch/public_monitor.py`, `dashboard/index.html`
  (toggleable institutional-break annotations on policy/UZONIA and
  liquidity charts, methodology timeline table + CSV; uz/en/ru with
  generated Uzbek script variants), `tests/test_structural_breaks.py`
  (new, 6 tests), `tests/dashboard_browser.py`,
  `docs/STRUCTURAL_BREAKS.md` (new), `PROJECT_PROGRESS.md`.
  No workflow files touched.
- Base commit: `e045f70` (B12 progress merge, PR #25), verified clean
  and synced before starting.
- Breaks (effective date, precision): FX liberalisation 2017-09-05
  (announced 2017-09-02, PF-5177; effective date secondary, flagged
  partially verified); policy rate introduced 2020-01-01;
  inflation-targeting framework 2020 (year); banking reform strategy
  2020-05-12–2025 (period, PF-5992); corridor widened to ±2pp
  2021-08-01; corridor introduction unresolved (no primary official
  source, no chart/model use); deposit auctions fixed-rate/full
  allotment 2022-03 (month); UZONIA methodology approved 2022-07-21;
  operational target UZONIA≈policy rate 2022-12-15; FX reserve ratio
  18→14% and averaging 80→100% 2024-07-01; reserve-base expansion
  begins + FX ratio 10.5% 2025-04-01; UZONIA base deposits→REPO
  2025-08-01 (announced 2025-07-25); absorption deposit auctions→1-week
  CBU bonds 2025-08-01; reserve-base scope 10→15% + FX ratio 9.5%
  2025-10-01; FX ratio 8.5% 2026-01-01 (reported 15→20% scope step
  unverified, not encoded); FX ratio 7% 2026-07-01; absorption
  bonds→7-day REPO auctions 2026-07-16; CBUSS launched 2026-09
  (month); reserve-base expansion toward 2030 scheduled (year,
  exact future steps unpublished).
- Sources fetched and SHA-256 hashed 2026-12-25: lex.uz PF-5177 and
  PF-5992; CBU concept, policy-rate, operations, corridor-2021,
  UZONIA-target, UZONIA-2025, reserve page, reserve-2024, REPO-2026
  and CBUSS pages; Money Market and Liquidity Reviews 2025Q3/Q4 PDFs.
  Validation enforces official hosts, hash format, precision/date
  agreement, affected IDs in registry, scheduled≠realised, unresolved
  records not chart/model usable, and coverage regression.
- Tests: 6 new targeted; full suite 114 passed; dashboard JS syntax
  checked; genuine check against live snapshot
  `lw-d3221e8c21eec9e7b359` (87 registry IDs, all affected IDs exist)
  and local genuine-data render. Local Playwright unavailable; CI
  browser check pending on the PR.
- Deployment verification: PR #26 (implementation
  `72d5884d49a3bb91d7f0a22528385d1053e28672`, browser-test fix
  `8e3859612b08dda0b790ad9cc915b019e879045e`; test + browser checks
  passed after the fix) merged as
  `f45f88058d0ede8e493ead666c7702caacc6e474`; main release run
  51770058520 succeeded, release `lw-6f1cea12cff772bf9f71` generated
  2026-12-25T10:37:35Z, public-data
  `c070d031ddb00ad64608fc6ebd8164eed5f34ad7`. Live snapshot/index
  SHA-256 match the manifest; public monitor passed (daily through
  2026-12-24, 50/50 samples, registry 87, breaks 19 = 17 realised +
  1 scheduled + 1 unresolved, 81 registry break references).
  Hash-identical live index rendered locally: annotation toggles on
  home/liquidity charts, 20-row timeline, mobile fit, no page errors;
  direct Chromium navigation to Pages is blocked by the local proxy.
- Next actionable task: B14 reproducible automated commentary.

### B14 increment record

- Modified: `liquiditywatch/commentary.py` (new), `liquiditywatch/release.py`,
  `liquiditywatch/public_monitor.py`, `dashboard/index.html`,
  `tests/test_commentary.py` (new), `tests/dashboard_browser.py`,
  `docs/COMMENTARY.md` (new), `README.md`, `PROJECT_PROGRESS.md`.
- Base: B13 progress merge `a6e3b3f` (local tree-equivalent `af895aa`).
- Genuine snapshot audit 2026-12-25 against live release
  `lw-6f1cea12cff772bf9f71`: 13 items (observed 6, accounting 4,
  association 1, interpretation 1, unavailable 1), as of 2026-12-24,
  latest quarter 2026-Q3; UZONIA 13.74% vs policy 14.00% (spread −0.26 pp),
  latest certified structural liquidity 109.719 trln UZS on 2026-12-21
  (352/740 days), quarterly benchmark 87.3 trln, decomposition residual
  +0.3 trln official inconsistency, autonomous identified +10.6 trln with
  +2.3 trln residual at 2/3 completeness, concentration 66%/46%,
  UZONIA–absorption correlation −0.55 over 90 matched days (association
  only). All languages inspected, including generated Uzbek Cyrillic and
  alternate-Latin variants.
- Tests: Sprint 3 gate targeted suite (autonomous factors, decomposition,
  structural breaks, commentary, monitor, dashboard) passed; full unit
  suite passed (120 tests); dashboard JS syntax checked; release validation
  recomputes commentary from the genuine snapshot.
- Limitations: commentary is deterministic template text, not editorial
  analysis; interpretation items describe accounting composition only.
  No forecast is made.
- Ship/live: PR #28 implementation `61be98d06b64590ce8e483b64c068b7d34fdb790`
  plus browser-panel fix `7a5740b9df7e4c0e50b71d15b392ae5701f35dd8`
  (first browser CI failed: panel sat after the no-report-periods early
  return; reproduced locally with Playwright and fixed), merged
  `fd77029890c236af0f2024e59bdf7e5929e6910e`; PR checks test x2 + browser
  green. Main release `lw-29c987bb4e7c7677b918` generated
  2026-12-25T10:58:23Z, public-data `24e34f6c2177bdaf8cf836f7d1b5befdfcc980e9`;
  live homepage/manifest/snapshot HTTP 200, hashes match manifest, public
  monitor passed (daily through 2026-12-24, 50/50 samples, registry 87,
  commentary 13 items). Hash-identical live index rendered: commentary
  panel 13 items in uz-Cyrl/uz-Latn/en/ru, mobile fit, no page errors.
  Sprint 3 gate passed.
- Next actionable task: B15 analytical homepage hierarchy (Sprint 4).

### B15 increment record

- Modified: `dashboard/index.html`, `tests/test_dashboard.py`,
  `tests/dashboard_browser.py`, `PROJECT_PROGRESS.md`.
- Base: B14 progress merge `54cb3663ecba3faff20bd3caac3eca7926f4a990`.
- Genuine snapshot render 2026-12-25 against live snapshot (daily through
  2026-12-24): UZONIA 13.74%, policy 14%, spread −0.26 pp; certified
  structural liquidity 109.72 trln UZS on 2026-12-21 (352/740 days,
  2026-12-24 unavailable), official 2026-Q3 average 87.3 trln
  (+12.9 vs previous quarter, reconciled provisional), excess C−R
  23.69 trln; ΔL −0.42 trln (2026-12-16→21 certified pair), UZONIA
  −0.02 pp over 30 observations, reported-cell turnover sum 1,160.2 bn
  UZS (4/8 cells, lower bound; previous-20-day median 1,766.7),
  concentration 66%/46%; reserve ratios 4%/7%, averaging 1.0,
  absorption 89.41 trln, provision unavailable on 2026-12-24 (last
  numeric 0.11 trln on 2026-12-21); drivers identified +10.6 trln,
  residual +2.3 trln, completeness 2/3; registry 87 indicators
  (54 current, 23 awaiting publication, 2 under review,
  8 source unavailable), 50 sample checks.
- Screenshots inspected: desktop 1440px and mobile 390px in Uzbek
  Latin, English, Russian and Uzbek Cyrillic; nav one line, no
  duplicated headings, generic KPI row hidden on Home, existing
  UZONIA chart/table preserved below the hierarchy. Template weight
  180,371 → 197,769 bytes (+9.6%); rendered snapshot page about
  1.29 MB → 1.30 MB.
- Tests: targeted dashboard template test passed; full unit suite
  passed (121 tests); dashboard JS syntax checked; minimal-fixture
  render of the homepage verified without snapshot sections;
  browser smoke test extended (8 home sections, KPI row hidden,
  outlook text, all languages).
- Limitations: outlook is explicitly unavailable until Sprint 5
  forecast validation; corridor bounds remain outside the verified
  snapshot; turnover card is a reported-cell lower bound, not total
  turnover; funding-pressure/momentum are transparent stated-window
  changes, not a composite index.
- Ship/live: PR #30 implementation
  `6697756c0ca5f666a0ee67f2f1057206a2120606`, checks test x2 + browser
  green, merged `c8a491085442afde70be6b0848b3688da389541a`. The
  dashboard-release publish workflow then failed its test job
  (run 51781040492, 25s) on a pre-existing stale assertion:
  `#catalogKey option` count hardcoded 24 vs 76 catalogue entries
  since quarterly reviews/autonomous factors were added; reproduced
  locally with the B14 template against the same snapshot, so not a
  B15 regression. Workflow files cannot be written by the Muse
  GitHub App; the exact fix for Sobir is in
  `.github/workflows/dashboard-release.yml`: replace
  `assert p.locator('#catalogKey option').count()==24` with a
  count derived from `catalog(DATA).length`, and likewise the two
  `==24` indicator-count assertions in the all-data CSV block.
  PR #31 (`3d1004ebef6d7b8da569b635a178c568758195bb`, checks test x2 +
  browser green, merged `58288cb844d6b9fe74c370794751aabb63f58ed4`)
  records the homepage hierarchy in the release manifest
  (`release.homepage`, tamper-validated) and triggered the release
  build/deploy route. Main release `lw-cb832cd4fa68f2c08cc3` generated
  2026-12-25T12:10:26Z, public-data `7919965`; live homepage,
  manifest and snapshot hashes match, public monitor passed (daily
  through 2026-12-24, 50/50 samples, registry 87, commentary 13),
  hash-identical live index rendered with all 8 homepage sections.
- Next actionable task: B16 interactive contribution waterfall.

### B16 increment record

- Modified: `liquiditywatch/liquidity_decomposition.py` (waterfall
  model schema 2, certified daily stocks), `liquiditywatch/public_monitor.py`
  (waterfall/cumulative/broken-bridge validation), `dashboard/index.html`
  (SVG waterfall, layer/quarter/daily selectors, table, CSV/PNG,
  global `link()` fix), `tests/test_liquidity_decomposition.py`,
  `tests/dashboard_browser.py`, `docs/LIQUIDITY_DECOMPOSITION.md`,
  `PROJECT_PROGRESS.md`.
- Base: B15 progress merge `ac569dc`.
- Genuine snapshot check 2026-12-25: identity 2026-Q3
  74.4 −0.8 +13.4 +0.3 = 87.3 trln UZS (official inconsistency
  unresolved); autonomous 2026-Q3 +10.8 −0.2 +2.3 residual,
  completeness 2/3, three unavailable memo channels; daily custom
  2025-12-18→2026-12-21 exact +67.49; 2026-Q1 identity bridge
  broken (excess unavailable), cumulative unknown, not zero;
  352 certified daily stocks.
- Shipped: PR #33 merged `f6e567d` (implementation `a288f0e`),
  PR #34 merged `270f979` (waterfall manifest in `release.py`,
  triggers the release route because the dashboard-release workflow
  still has the stale catalogue-count assertion). Checks: test×2 +
  browser green on both PRs; full suite 123 tests.
- Live verification 2026-12-25: release `lw-e4affa6aea22568b4c1a`
  generated 2026-12-25T12:32:03Z, public-data `df11b88`, live
  index/snapshot hashes match manifest, public monitor passes
  (waterfall layers, 352 certified stocks, daily through
  2026-12-24), hash-identical live index rendered: identity
  74.4 −0.8 +13.4 +0.3 = 87.3, daily selectors
  2026-12-16→2026-12-21, mobile 390px no overflow, no page errors.
- Next: B17 historical liquidity regimes.
- Screenshots inspected desktop/mobile, en/ru/uz-Cyrl/uz-Latn;
  CSV/PNG downloads exercised; no page errors, no mobile overflow.

### B17 increment record

- Modified: `liquiditywatch/liquidity_regimes.py` (new),
  `liquiditywatch/release.py`, `liquiditywatch/indicator_registry.py`,
  `liquiditywatch/public_monitor.py`, `dashboard/index.html` (regime
  panel, home card, catalogue, methodology), `tests/test_liquidity_regimes.py`
  (new), `tests/dashboard_browser.py`, `docs/LIQUIDITY_REGIMES.md` (new),
  `README.md`, `PROJECT_PROGRESS.md` (includes B16 deployed/verified
  record from the previously unpushed progress commit).
- Method: descriptive rules only; near-balanced band 2 trln UZS
  (about sample median daily excess), absorption-led at net-operations
  share ≥50%, monthly floor 10 certified days + 50% coverage,
  spread-pressure overlay >+0.5pp, concentration overlay ≥70%.
  No latent-state model on seven official quarters.
- Genuine snapshot check 2026-12-25: daily counts above; monthly
  periods 2024-01–03 absorption-led, 2024-04–05 excess-led,
  2024-06–2025-03 absorption-led, isolated 2025-05 and 2025-07;
  quarterly absorption-led 6/7, 2026-Q1 composition unavailable;
  sensitivity monthly labels unchanged at 0/1/2 trln bands.
- Tests: 5 new targeted; full suite 128 passed; JS syntax checked;
  genuine-data render inspected desktop/mobile (home regime card,
  quarterly/monthly tables). Browser smoke extended for CI.
- Limitations: monthly layer ends 2025-07 by coverage, not by regime
  change; quarterly composition missing 2026-Q1; descriptive labels
  must not be read as official assessments or causal break effects.
- Shipped: PR #35 merged `8c95f4a` (implementation `ad9fa13`);
  checks test×2 + browser green; full suite 128 tests.
- Live verification 2026-12-25: release `lw-0343e139794854f69207`
  generated 2026-12-25T14:30:56Z, public-data `1fc733b`, live
  manifest `liquidity_regimes` certified_days 352, daily counts
  absorption-led 259 / near-balanced 32 / offsetting 31 /
  excess-led 30, monthly eligible 17, quarterly absorption-led 6/7,
  latest quarter 2026-Q3 absorption-led; daily through 2026-12-24.
- Next actionable task: B18 indicator comparisons.

### B18 increment record

- Modified: `liquiditywatch/comparisons.py` (new),
  `liquiditywatch/release.py`, `liquiditywatch/indicator_registry.py`,
  `liquiditywatch/public_monitor.py`, `dashboard/index.html`
  (Research comparison panel, methodology formula),
  `tests/test_comparisons.py` (new), `tests/test_dashboard.py`,
  `tests/dashboard_browser.py`, `docs/COMPARISONS.md` (new),
  `README.md`, `PROJECT_PROGRESS.md`.
- Base: local HEAD `94f4d58` (B17 progress; content = main merge of
  PR #36, B17 live release `lw-0343e139794854f69207`). Built and
  committed locally only; no GitHub writes.
- Method: catalogue generated from the exact snapshot plus pinned
  RemitWatch input; extraction descriptors let the dashboard
  re-extract points from the same snapshot, mirroring Python.
  Frequency-separated matched intersection; transforms and
  association as in the B18 row above; defaults precomputed in
  Python and validated by recomputation (release validation,
  manifest summary, public monitor, registry entry).
- Genuine snapshot check 2026-12-25 (live snapshot hash-verified
  against its manifest): 66 series available (daily 25, monthly 12,
  quarterly 29), 8 unavailable; daily default matched n=352
  (L–UZONIA Pearson −0.244, Spearman −0.716), monthly n=79
  (base–cash 0.984/0.966), quarterly n=7 with coefficients withheld
  below n=8. Registry rebuilds 88 → 89; augmented genuine bundle
  passes release validation and public-monitor bundle check
  (commentary rebuilt after registry, as in the release build).
- Tests: 6 new targeted + 1 template; full suite 135 passed; JS
  syntax checked; genuine-data render inspected desktop 1440px and
  mobile 390px in English, Russian, Uzbek Cyrillic and alternate
  Latin (daily/monthly/quarterly defaults), JS matched n and
  coefficients identical to Python defaults, no mobile overflow,
  one-line nav unchanged. Browser smoke extended for CI.
- Limitations: quarterly association withheld until at least eight
  matched quarters; index transform unavailable for non-positive
  bases (z-score shown, labelled); policy daily coverage denominator
  is interval calendar days, so matched share is shown as — for step
  series; review-indicator Uzbek/Russian labels are LiquidityWatch
  translations pending native review; corridor/inflation/FX/deposit-
  loan/broad-aggregate series remain un-ingested and unavailable.
- Shipped: PR #37 merged `1820806` (implementation `2d48ff0`, plus
  browser-wait `3b06f98` and lazy-pandas `8065c84` fixes: the CI
  browser job installs only playwright, and B18's import chain pulled
  pandas at module level via `daily.py`; pandas is now lazy-imported
  in `parse`, clean-venv import verified, browser smoke passes
  locally). PR checks test×2 + audit green; full suite 135 tests.
- Live verification 2026-12-25: release `lw-2c94f07638f0c028d0b4`
  generated 2026-12-25T15:46:52Z, public-data `9fdb1e5`, live
  manifest `comparisons` series_available 66 (daily 25, monthly 12,
  quarterly 29), unavailable 8, default matched n daily 352 /
  monthly 79 / quarterly 7; daily through 2026-12-24.
- Next actionable task: B19.

### B19 increment record

- Base: local HEAD `f9496c1` (B18 progress record, unpushed; preserved
  as parent). Branch `feat/b19-i18n`, local only — no GitHub writes or
  approval cards started, per instruction for the night of 2026-12-25.
- Audit findings: frontend strings already lived in 18 uz/en/ru
  dictionaries with exact key/length parity, but unregistered and
  scattered; review/derived names existed only inside comparisons
  (27 of 29 review indicators) while the registry still reported the
  B06-era 58 missing uz/ru slots; catalogue review labels were English
  slugs in every language; reconciliation/decomposition status labels
  fell back to old Latin in Cyrillic/latest-Latin modes; Cyrillic
  conversion mixed alphabets in formulas (Л = C − Р + A − П), rendered
  MB as Мб and cbu.uz as cбу.уз; trillion-unit catalogue labels were
  not localised; no catalogue search.
- Implementation: `liquiditywatch/i18n.py` central dictionary +
  converter + audit; registry/comparisons wired to it (comparisons
  re-exports for compatibility); dashboard `I18N` registry, script
  fixes, registry-name catalogue labels, `unitLabel`, localised
  catalogue search; `docs/I18N.md`; README note.
- Tests: 11 new targeted (`tests/test_i18n.py`), 1 stale registry
  assertion updated (gold names filled); full suite 146 passed;
  browser smoke (`tests/dashboard_browser.py`) passed locally in a
  /tmp venv with cached Chromium; rendered audit (synthetic fixture +
  decomposition/regimes/comparisons/commentary/breaks/registry) at
  1440px and 390px across all tabs and uz-Cyrl/uz-Latn/en/ru: nav one
  line, no horizontal overflow, no placeholder/undefined/NaN text, no
  duplicated visible headings, catalogue label + search verified in
  each language; screenshots inspected (home uz-Latn desktop, home
  uz-Cyrl mobile, catalogue mobile).
- Limitations: translations editorial; native review pending for the
  five terms in `NATIVE_REVIEW_PENDING`; base Uzbek remains old Latin
  internally by design (single source, converted at render); B19 is
  Tested, not deployed — live site unchanged.
- Resume step: push branch `feat/b19-i18n` (includes B18 progress
  `f9496c1` as parent), open PR, merge if checks pass, verify release
  deploy/live hashes/monitor/render, then progress-record PR marking
  B19 deployed/verified. Next milestone after shipping: B20.

### B20 increment record

- Audit: downloads were scattered per-panel CSV/PNG buttons; catalogue
  CSV repeated source URL/unit/frequency/snapshot on every row; no
  Excel, codebook, sources/revisions/quality tables, manifest, citation
  or bundle. Release package is exactly four files and publish
  workflows copy a fixed list (cannot be edited via the GitHub App), so
  the bundle is generated client-side from the embedded snapshot.
- Implementation: `liquiditywatch/downloads.py` (collect/codebook/
  sources/quality/revisions, deterministic CSV/Excel/ZIP, manifest,
  citation, `validate_bundle`, CLI), dashboard download centre
  (`downloadText` registered in `I18N`, tidy rows from catalogue +
  remittances + derived spread/implied target, stored-zip writer,
  SpreadsheetML Excel writer, WebCrypto manifest hashes, inventory
  table), release-audit downloads summary + validation, public-monitor
  check, `docs/DOWNLOADS.md`, README note.
- Tests: 4 new targeted (`tests/test_downloads.py`: tidy/missing/
  dedup, byte-reproducibility + tamper rejection, Excel sheets/values,
  summary counts), 1 template test, browser smoke extended (centre in
  all languages, codebook/bundle/Excel downloads opened and checked);
  full suite 151 passed.
- Limitations: dashboard Excel is generated SpreadsheetML (values only,
  no styling beyond frozen header); Python CLI Excel uses openpyxl.
  B20 Tested, not deployed — live site unchanged.
- Resume step: push stack `feat/b19-i18n` + B20/B21 commits, open PR,
  merge if checks pass, verify release deploy/live hashes/monitor/
  render, then progress-record PR. Next milestone: B21.

### B21 increment record

- Baseline (pre-B20, genuine-scale fixture, local Chromium): template
  245,854 bytes (gzip 77,902), rendered 487,071 (121,536), snapshot
  231,295 (42,316), load median 386.5 ms incl. 300 ms harness wait,
  DOM home 287 / reports 1,040 / methodology 306, 17 sub-36px targets,
  no overflow 320/390/768 × 4 languages, nav scrollable below 768px.
- Implementation: chart pixel-bucket downsampling (first/min/max/last
  per bucket, null breaks kept, hover geometry full), cached
  Date.parse, loop min/max, width-only resize guard + passive listener,
  content-visibility, skip link + main id, roving-tabindex keyboard
  nav/subnav with focus restore, th-scope/aria-live MutationObserver,
  40px controls / 36px links / 24px checkboxes, focus-visible,
  reduced-motion; `docs/PERFORMANCE.md`; README note.
- After: template 268,054 (gzip 85,354; growth is B20), rendered
  509,271 (128,717), snapshot unchanged, load median 368.7 ms, home
  DOM 288, methodology 368, sub-36px targets 7 (checkboxes in 40px
  labels), overflow still 0 everywhere, no page errors.
- Sprint 4 gate: full suite + browser smoke (incl. B20 downloads, B21
  keyboard/targets/scope assertions) + desktop/mobile screenshots
  inspected. B21 Tested, not deployed — live site unchanged.
- Resume step: push stack `feat/b19-i18n` + B20 + B21 commits, open
  PR, merge if checks pass, verify release deploy/live hashes/monitor/
  render, then progress-record PR marking B19–B21 deployed/verified.
  Note the dashboard-release workflow stale catalogue-count assertion
  (hardcoded 24) still needs Sobir's workflow edit; release route works.
  Next milestone: B22 forecast feasibility.

### B22 increment record

- Base: local stack `3a1ee60` (B21). Genuine check against live B18
  snapshot release `lw-2c94f07638f0c028d0b4` fetched read-only from
  `public-data` (9fdb1e5); augmented bundle release-validate + public
  monitor passed, registry 89→90, names_missing 0.
- Implementation: `liquiditywatch/forecast_feasibility.py`, docs,
  release/registry/monitor integration, dashboard Research panel +
  CSV + home outlook counts, central i18n name, methodology entry.
- Tests: 4 new targeted (ADF stationary vs random walk, sparse-L /
  quarterly / policy decisions, tamper + published-forecast gating),
  1 template test, browser smoke extended (panel all languages + CSV
  download); full suite 157 passed; JS syntax checked; genuine render
  desktop/mobile, no overflow/page errors.
- Limitations: ADF asymptotic critical values, constant-only;
  calendar month-end is a proxy for the unpublished reserve
  maintenance calendar; no vintages, so evaluation is
  pseudo-real-time. B22 Tested, not deployed — live unchanged.
- Resume step: push stack incl. B22, PR, merge if checks pass, verify
  live, progress PR. Next milestone: B23 benchmarks.

### B23 increment record

- Base: local B22 commit `2b978e3`. Genuine check on live B18
  snapshot augmented with B22+B23: release validate + public monitor
  passed, registry 90→91, names_missing 0.
- Implementation: `liquiditywatch/forecast_benchmarks.py`, docs,
  release/registry/monitor integration, dashboard Research benchmark
  panel (target/horizon selectors, table, CSV), central i18n name,
  methodology entry.
- Tests: 6 new targeted (exact methods, missing/seasonal gap, SES
  no-lookahead, AR(1) explosive, rolling metrics, gating/tamper),
  1 template test, browser smoke extended (panel/selectors/all
  languages/CSV); full suite 164 passed; JS syntax checked; genuine
  render desktop/mobile, no overflow/page errors.
- Limitations: preliminary diagnostics, not B25; pseudo-real-time
  final data; MASE seasonal denominator makes trending monthly
  stocks look favourable — read with MAE in target units. B23
  Tested, not deployed — live unchanged.
- Resume step: push stack incl. B22+B23, PR, merge if checks pass,
  verify live, progress PR. Next milestone: B24 model evaluation.

### B24 increment record

- Base: local B23 commit `609d94a`. Genuine check on live B18
  snapshot augmented with B22+B23+B24: release validate + public
  monitor passed, registry 91→92, names_missing 0.
- Implementation: `liquiditywatch/forecast_models.py`, docs,
  release/registry/monitor integration, dashboard Research model
  panel + CSV, central i18n name, methodology entry.
- Families: ARIMA/SARIMA (BIC), direct ridge ARDL, VAR/BVAR-style
  shrinkage in differences, Kalman state-space, damped ETS
  accepted for backtest/research; nonlinear ML rejected, ARDL
  rejected for remittances, VAR rejected outside complete systems;
  no-go targets not modelled. Predictors lagged origin-known only.
- Tests: 5 new targeted (AR recovery, future-perturbation
  invariance, predictor/system gating, verdicts, build/tamper),
  1 template test, browser smoke extended (panel all languages +
  CSV); full suite 170 passed; JS syntax checked; genuine render
  desktop/mobile, no overflow/page errors.
- Limitations: MA terms omitted; full-sample orders/residuals are
  in-sample diagnostics, not forecast skill; calendar month-end is
  a proxy for the unpublished reserve-maintenance calendar. B24
  Tested, not deployed — live unchanged.
- Resume step: push stack incl. B24, PR, merge if checks pass,
  verify live, progress PR. Next milestone: B25 backtesting.

### B25 increment record

- Base: local B24 commit `bc19422`. Genuine check on live B18
  snapshot augmented with B22–B25: release validate (20.4 s,
  includes backtest recomputation) + public monitor passed,
  registry 92→93, names_missing 0. Backtest build ~15 s genuine.
- Implementation: `liquiditywatch/forecast_backtest.py`, docs,
  release/registry/monitor integration, dashboard Research
  backtest panel (target/horizon selectors, table, CSV), central
  i18n name, methodology entry.
- Result: benchmark retained 44/48; complex selected 4, all
  conditional (absorption 7d ARDL, currency 1m/3m SARIMA, weighted
  rate 3m ARIMA); go-research correspondent/UZONIA/spread 7/30d
  retain moving-average/SES, eligible for B26. Advanced models
  systematically worse for turnover/remittances/UZONIA-90d.
- Tests: 6 new targeted (chronology, future-perturbation
  invariance, known-error interval rule, selection rule, DM,
  build/tamper), 1 template test, browser smoke extended;
  full suite 177 passed; JS syntax checked; genuine render
  desktop/mobile, no overflow/page errors.
- Limitations: pseudo-real-time final data (no vintages);
  champion chosen on same backtest (conservative multiplicity);
  interval coverage poor for hard-trending conditional targets
  (absorption 90d 26.2%) — B26 must suppress unreliable
  intervals. B25 Tested, not deployed — live unchanged.
- Resume step: push stack incl. B24+B25, PR, merge if checks
  pass, verify live, progress PR. Next milestone: B26 intervals.

### B26 increment record

- Base: local B25 commit `932d3c9`. Genuine check on live B18
  snapshot augmented with B22–B26: release validate + public
  monitor passed, registry 93→94, names_missing 0.
- Implementation: `liquiditywatch/forecast_publication.py`, docs,
  release/registry/monitor integration, home outlook cards,
  Research chart/table/CSV, central i18n name, methodology entry;
  homepage manifest outlook now
  `model_projection_eligible_cells_only`.
- Published (origin 2026-12-24): correspondent 7d/30d central
  24,744.65 bn UZS, 80% bands 21,711.8–26,999.5 / 21,397.8–26,767.9;
  UZONIA 13.749% (13.448–14.090) / 13.739% (13.264–14.240);
  spread -0.251pp (-0.552–0.015) / -0.261pp (-0.705–0.144).
  Estimated target dates 2026-12-31 / 2027-01-22.
- Suppressed: 4 conditional complex selections research-only;
  9 no-go targets unavailable. Stale-origin suppression tested.
- Tests: 5 targeted + 1 template, browser smoke extended;
  full suite 183 passed; JS syntax checked; genuine render
  desktop/mobile inspected, no overflow/page errors.
- Limitations: pseudo-real-time backtest basis; year-end
  correspondent spike makes central value far below last
  observation — bands carry the information. B26 Tested, not
  deployed — live unchanged.
- Resume step: push stack incl. B26, PR, merge if checks pass,
  verify live, progress PR. Next milestone: B27 scenario simulator.

### B27 increment record

- Base: local B26 commit `28b98c9`. Genuine augmented snapshot:
  release validate + public monitor passed, registry 94→95,
  names_missing 0.
- Implementation: `liquiditywatch/scenario_simulator.py`, docs,
  release/registry/monitor integration, Research simulator panel
  (presets, sliders+numeric inputs, waterfall canvas, component
  table, CSV/PNG), central i18n name, methodology entry; JS
  mirrors the Python accounting exactly.
- Examples above in the B27 row; reserve-base-missing and
  out-of-bounds/infeasible cases tested.
- Tests: 6 targeted + 1 template, browser smoke extended
  (preset, languages, CSV/PNG); full suite 190 passed; JS syntax
  checked; genuine render desktop/mobile, no overflow/errors.
- Limitations: identity arithmetic only — behavioural responses,
  timing and second-round effects are outside the simulator by
  design and labelled as such. B27 Tested, not deployed.
- Resume step: push stack incl. B27, PR, merge if checks pass,
  verify live, progress PR. Next milestone: B28 automated updates.

### B28 increment record / Sprint 5 gate

- Base: local B27 commit `a6ce988`. Genuine augmented snapshot:
  release validate + public monitor passed, registry 95→96,
  names_missing 0.
- Implementation: `liquiditywatch/forecast_operations.py`, docs,
  release (previous-vintage carry from baseline)/registry/monitor
  integration, Research operations panel + CSV, central i18n
  name, methodology entry.
- Simulations: append-only/superseded/idempotent vintage;
  degraded UZONIA cells from fabricated matured vintages
  (coverage 0%, MAE ~4.99pp); tamper rejection. Stale-origin
  suppression covered in B26 tests.
- Sprint 5 gate (B22–B28): feasibility no-go honoured, benchmarks
  retained 44/48, only 6 eligible cells published with conformal
  bands, simulator accounting-only, operations monitoring live
  in snapshot. Full suite 195 passed; browser smoke passed
  locally; JS syntax checked; genuine renders desktop/mobile,
  no overflow/page errors.
- Limitations: no matured vintages yet (first horizon not
  elapsed); pseudo-real-time backtest basis; separate forecast
  schedule needs owner workflow change. B28 Tested, not deployed.
- Resume step: push stack incl. B26–B28, PR, merge if checks
  pass, verify live, progress PR. Next milestone: B29 unit tests.

### B29 increment record

- Base: local B28 commit `5ef3ca5`. No GitHub writes; live unchanged.
- Coverage: `python -m liquiditywatch.coverage_audit` (stdlib
  `sys.monitoring`, line coverage only, ~95 s) — 204 tests passed,
  8,624/10,961 = 78.7%. Plain suite ~20 s. Low-coverage modules are
  CLI/orchestration (`verify_live`, `public_monitor`, `release`,
  `history`) exercised genuinely in B31; not hidden.
- Defects/gaps fixed: `acquire.fetch` previously read a sentinel limit
  without enforcing it, never revalidated the final URL, retried without
  jitter/Retry-After and skipped 408/425; `history.Fetcher` robots fetch
  was unretried, strict-decode and size-sentinel only; workbook candidates
  were accepted on `PK` prefix alone (now full XLSX ZIP structure);
  daily HTML exports had no type check.
- Tests: 9 new (`test_b29_unit_hardening.py`); full suite 204 passed.
- Limitations: line coverage only; browser JS covered by smoke/render,
  not line-instrumented. B29 Tested, not deployed. Next: B30 regression.

### B30 increment record

- Base: local B29 commit `d76954b`. No GitHub writes; live unchanged.
- Golden fixture hashes pin download text members; XLSX/ZIP reopened and
  value/byte-checked. Manifest golden initially failed across builds —
  root cause openpyxl wall-clock `dcterms:modified`; fixed in
  `downloads._excel_bytes` (core.xml normalised), verified byte-identical
  bundles 1.2 s apart.
- Schema compatibility: legacy minimal snapshot renders; revision-log
  counts golden; break citations official+hashed+trilingual.
- Browser matrix 320/390/768 × 4 languages × all tabs: no overflow, no
  placeholder leakage; full smoke 43 s passed.
- Tests: 6 new; full suite 210 passed. B30 Tested, not deployed.
  Next: B31 end-to-end.

### B31 increment record

- Base: local B30 commit `c88d7f8`. Genuine build against live baseline
  fetched read-only; candidate in `/tmp/lw-b31/candidate`, production
  untouched. Full evidence in `docs/E2E.md`.
- New `liquiditywatch/e2e_audit.py` (read-only staged audit CLI).
- Tests: 3 new simulated-failure; full suite 213 passed (see B32 record
  if recount differs). B31 Tested, not deployed. Next: B32 resilience.

### B32 increment record

- Base: local B31 commit `6ec04b9`. Chaos matrix in
  `tests/test_b32_chaos.py` (6 tests) + existing monitor/release/package
  suites; runbook matrix appended to `docs/RECOVERY.md`.
- Defect found/fixed: bearer-token redaction leak in
  `failure_diagnostic`.
- Full suite 219 passed. B32 Tested, not deployed. Next: B33 independent
  live verification.

### B33 increment record

- Base: local B32 commit `1692be8`. Live files fetched read-only and
  compared with B31 genuine candidate; evidence in
  `docs/LIVE_VERIFICATION.md`. No code change needed; B33 Tested.
  Next: B34 final certification (requires push/deploy approval).

### B34 increment record

- Base: local B33 commit `89b75b6`. Certification pack written; status
  **Implemented, unverified** — deployment is the only remaining step and
  requires Sobir's approval cards. No GitHub writes were started.


## Deployment record 2026-12-26

- PR #38 merged `19b0c57` (CI fix `e7c7386`, test x2 green). Release `lw-39b4fc77fccc1107ab46` generated 2026-12-25T20:03:53Z; live snapshot/index SHA-256 match manifest; registry 96, names_missing 0; forecast publication 6 cells origin 2026-12-24; downloads 20,238 observations; daily through 2026-12-24. Hash-identical live index rendered mobile (latest Uzbek Latin, UZONIA 13.74%, L 109.72 tn 2026-12-21, blank provision unavailable). B01-B34 deployed and verified.

## 2026-12-26 independent implementation audit

- Reviewed main b00ed59 against public-data dcf7f15 (lw-39b4fc77fccc1107ab46). Prior B34 sign-off overstated test coverage. Dashboard-only publication 51840282170 failed independently of the successful data release.
- 3c2c7ce restores a pinned, hash-checked regression fixture in CI. Previously nine snapshot tests skipped. 219/219 passed locally and in run 51975726373.
- 9e68433 reproduces calculations as of the release day while retaining current-time monitoring. Local package audit passed all five stages, including derived recalculation and reopening 13 downloads. Rebuilt HTML hash matches persisted manifest. No previous snapshot supplied for chain comparison.
- Remaining limits: June 2026 monthly endpoint, CBUSS unavailable, 2026-Q2 structural reconciliation unresolved (2/52 complete days), Q3 provisional (1/64). Six projections cover correspondent balances, UZONIA and its spread only. Backtests use final revised data.
- Browser workflow 1b6c386 fixed stale catalogue checks, export selectors, mock-clock lifetime and component checks. GitHub Actions 51976611941 passed all five viewport/language combinations and deployed. Live monitor 51976797051 passed after deployment. 5f7630c also adds automatic monitoring on successful main deployments. Next investigate Q2 provision blanks and the monthly source lag. Keep provisional labels.

## Programme 4.0 post-audit remediation (2026-12-26)

- Base main ff068ad; audit commits 3c2c7ce/9e68433/1b6c386/5f7630c/ff068ad
  preserved. Baseline verified: registry 96 (52 current/25 awaiting/8
  source-unavailable/11 under review), monthly Jan 2017–Jun 2026, daily
  through 2026-12-24, 7 quarterly reviews, 6 forecast cells.
- 4.1 Tested: Q3 bulletin absent all languages; monthly monetary aggregates
  discovered/ingested dynamically (Feb 2013–1 Dec 2026, identity-validated);
  CBUSS bounded retries + source-state taxonomy, still not integrated;
  96-indicator audit in snapshot, thresholds unchanged.
- 4.2 Tested: narrow corroborated derived-zero (63 days Apr–May/Jul–Aug
  2026 excl. spillover week, raw blank retained, certified series unchanged);
  turnover Q2 169.126 vs 175.0, Q3 159.9729 vs 160.0 reproduced, 8 identical
  deposit/REPO days flagged uncorrected; decomposition layers separated,
  Q3 residual +0.3 tn published (likely rounding/mixed precision).
- 4.3 Tested: prospective vintage archive (changed cells, append-only);
  evaluation bases separated; performance dashboard + CSV, failures published.
- 4.4 Tested: momentum/spread/absorption ratio/concentration/deposit
  dollarization (18.53%, 1 Dec 2026); corridor, credit/deposit, credit
  dollarization, real policy rate, credit growth explicitly unavailable;
  no composite score.
- 4.5 Tested: homepage hero structural chart, full-screen dynamic charts,
  recent findings, four languages, mobile render checked.
- 4.6 Tested: programme4 recompute-validated in release + public monitor;
  owner workflow changes documented (daily discovery cron; dashboard gate).
- Tests 225 passed (genuine fixture). Detail: docs/PROGRAMME_4.md.
  Deployment/live record appended after merge and verification.
- Programme 4.0 deployed: PR #40 (ee7b914) merged a2448b3; tests success,
  dashboard publish success, release run 51981904921 success, public health
  check success. Live release lw-ad4af2559a1898e3a823 (2026-12-26T17:26Z),
  snapshot SHA-256 00f13baf…7930 and index 11e0985a…a659 match manifest.
  Live programme4: audit 96 (54 current/23 awaiting/8 unavailable/11 under
  review — freshness moved with calendar, thresholds unchanged), monthly
  aggregates validated to 2026-12-01, corroborated-zero 63 days, forecast
  cells archived 12, matured 0. Mobile render of live bundle: hero present,
  8 sections, zero overflow in four languages, no page errors. Dashboard
  browser workflow failed in CI on main (also failed pre-PR on 19b0c57);
  same test passes locally — recorded limitation, not independently verified.

### Programme 4 audit follow-up
- db7e142 and ebb9645 check both concentration rings for explicit quarters and wait for visible translated regime headings. Browser run 51985252733 and foundation run 51985252736 passed.
- 5888a67 scheduled daily dynamic discovery at 08:17 UTC. Run 51985163548 validated the unchanged June 2026 workbook. Weekday ingestion remains separate. Upcoming work includes gating data releases on browser checks and resolving sparse provision coverage. No new economic observations published by these fixes.

## Programme 5.0 analytical depth & interpretation (2026-12-27, deployed)
- Baseline main 2db395b: owner already landed daily discovery (5888a67,
  08:17 UTC) and browser fixes (db7e142/ebb9645); runs passed. Remaining
  safeguard: browser gate on data-release build (owner workflow lines in
  docs/PROGRAMME_5.md).
- Corridor ±2pp from 2021-08-01 verified (CBU operations page); earlier
  bounds unavailable. UZONIA 13.74% 2026-12-24, position 0.44 of 12–16%.
- SIAT CPI table 4689 ingested (Jan 2024–Nov 2026, YoY); Nov 2026 7.0%,
  ex-post real policy rate 7.0pp, labelled backward-looking.
- CBU commercial-bank survey ingested (Feb 2013–1 Dec 2026, identity
  checked): claims/deposits 1.86x (2.25x year ago), deposits +40.1% YoY,
  claims +16.2% YoY. Claims = loans + other financial claims, never pure
  loans; credit dollarization unavailable (no currency split).
- Interpretation layer: 5 structured claims (uz/en/ru), accounting
  description not causal, residual published. No composite score; blank
  provision never zero; derived-zero layer unchanged.
- Dashboard: stance cards, interpretation section, corridor chart series;
  desktop/mobile x 4 languages zero overflow, browser smoke passes.
- Tests 228 passed (15 fixture-skipped locally). Detail docs/PROGRAMME_5.md.
- Deployed: PR #42 merged b9c698b (test x2 + browser green); release
  lw-67e472787f564b2d0fb7 generated 2026-12-27T02:26:49Z; live
  snapshot/index SHA-256 match manifest (8fc01175…/b72d14f5…); live
  programme5 corridor position 0.4355, real rate 7.0pp, claims/deposits
  1.8627, interpretation claims 5. Hash-identical live index rendered
  desktop/mobile x 4 languages: zero overflow, no page errors, no
  duplicate headings. Programme 5.0 deployed and live-verified.

## Programme 6.0 weekly brief, divergences, cycle panels (2026-12-27, deployed)
- From Judge PT's Markets-in-Vitro review, critically filtered: adopt
  liquidity dimensions, individual cycles, weekly publication; reject
  proprietary formulas, composite weights, risk-on labels, causal claims.
- Weekly Monetary Brief generated deterministically from the verified
  snapshot (ISO-week id from latest UZONIA date, 8 sections, uz/en/ru),
  archived in snapshot (cap 26, same-week replace, SHA-256 per brief);
  Reports tab archive selector, TXT + Telegram TXT downloads, A4 print.
  First brief 2026-W52 (2026-12-24), 18 claims.
- Homepage dimensions: level 87.3 tn (2026-Q3 official average),
  momentum +12.9 tn, acceleration -6.1 tn (quarterly only; daily
  certified sparse, blank provision never zero, not differenced),
  price spread -0.26pp/corridor 0.44, distribution top-3 66%,
  effectiveness claims/deposits 1.86x, outlook UZONIA 30d 13.74%.
- Six transparent divergence rules with evidence/periods/thresholds and
  half/double-threshold sensitivity; flagged at 2026-12-24: ex-post
  real rate 7.0pp with inflation +0.8pp/3m; deposit growth exceeds
  claims growth by 23.9pp YoY. Indeterminate when inputs insufficient.
- Seven individual cycle panels (liquidity, policy, inflation,
  deposits/claims, dollarization, fiscal, external indeterminate) with
  status/momentum/method/sparkline; NO composite score (null, monitor
  enforced); core CPI, credit/GDP, NPL/capital, housing, activity
  explicitly unavailable with missing inputs.
- Release validate() recomputes Programme 6 + archive regression guard;
  public monitor re-validates. Tests 231 passed (15 skipped), browser
  smoke passes, desktop/mobile x 4 languages zero overflow, no
  duplicate headings. Detail docs/PROGRAMME_6.md.
- Shipped PR #44; release runs 29/30 failed candidate verification
  (cycle points were tuples at build, lists after snapshot.json
  round-trip). Fixed PR #45 (builder emits JSON lists, validation
  unchanged, candidate round-trip regression test; tests 232 passed)
  + PR #46 release trigger. Live release lw-2285b6caf3a76e4ff218
  (2026-12-27T04:58:53Z): snapshot/index SHA-256 match release.json,
  brief 2026-W52, 2 flagged divergences, 7 cycles, composite null;
  brief/divergences/cycles rendered desktop/mobile x 4 languages.
  Programme 6.0 deployed and live-verified.
