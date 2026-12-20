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
