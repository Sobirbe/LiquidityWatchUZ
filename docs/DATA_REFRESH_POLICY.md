# Mandatory data refresh policy — Roadmap 3.1

Every production indicator must have a registered source, release frequency, expected publication lag/calendar, automated retrieval adapter, validation rules, revision handling and freshness status before release. This is an acceptance gate, not evidence of implementation.

## Scheduling
- Business-day checks: UZONIA, interbank rates, liquidity, repo/deposits, FX, policy rate/corridor.
- Daily release discovery: monthly monetary aggregates, balance sheets, credit, deposits, dollarization, remittances, inflation, and quarterly concentration/reviews. Respect official calendars, access restrictions, rate limits and bounded backoff; use conditional requests where supported.
- Weekly reconciliation of historical revisions; retain source hashes and dated vintages. Prefer CBUSS when verified, CBU bulletins as fallback; reconcile overlaps rather than silently switching definitions.

## Registry contract
For each indicator record stable ID, source URL, adapter, units, frequency, observation period, official release date if known, expected lag/calendar, last successful check, last successful retrieval, latest observation, next expected release, validation status, revision/vintage and dependency IDs. Unknown release dates remain unknown. Derived series inherit dependency freshness and recompute on verified changes.

## Pipeline
Discover release -> retrieve -> validate schema, units, dates, missing values and overlaps -> stage -> recompute dependent indicators and validated models -> test -> atomically persist verified snapshot -> deploy -> independently check live hashes and freshness. No missing-as-zero, silent stale labels, unverified model output or destructive overwrite. Retain last verified snapshot on failure and expose source-specific status. Distinguish no new release, retrieval failure, validation failure, overdue release and deployment mismatch. Avoid repeated alerts for unchanged failures.

## Acceptance tests
Registry completeness; fixture-based adapters; no-change idempotence; revision detection; missing/blank preservation; stale dependency propagation; failed-source recovery; candidate hash validation; browser freshness labels; successful live workflow and independent deployment check. No new indicator published until its adapter and checks pass.

## Current status
Existing weekday daily-source release and independent health checks are documented in README and PROJECT_PROGRESS. Monthly workbook, quarterly review and RemitWatch synchronization remain partially automated or manual. CBUSS access remains unverified. This policy does not implement or verify those missing adapters. Next implementation milestone: inspect existing workflows and registry, then close refresh gaps incrementally before expanding production coverage.
