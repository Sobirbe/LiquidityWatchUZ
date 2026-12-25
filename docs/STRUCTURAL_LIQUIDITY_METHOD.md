# Structural liquidity accounting — Phase 3.1.4

Official definition: CBU Money Market and Liquidity Review Q2 2026, p.4, https://cbu.uz/upload/iblock/811/5ossg50gq05vq1ib1m2bqtijgz839ewp/MMLS_Q-II_ENG-_2_.pdf#page=4 (see also https://cbu.uz/upload/medialibrary/d66/zy2yde7u0ptrbw6b9foenbz5waxs3ran/MMLS_Q_II_ENG_2_.pdf#page=4).

L = (C - R) + A - P, where C is national-currency correspondent balances, R is reserve averaging requirement, A and P are outstanding absorption and provision balances. Positive = surplus. Use common observation dates, units and stock definitions. Never substitute interbank turnover for CBU operation balances. Missing inputs yield null until official blank semantics are verified.

Official quarterly averages (trillion UZS): 2026Q1 55.4, Q2 74.4, Q3 87.3. Q3 source: https://cbu.uz/upload/medialibrary/4a4/nw558l3p50r7dwnpg334xc8wft3q0krk/Money_Market_and_Liquidity_Review_Q3_2026_Brief_Overview_EN.pdf#page=1. Q3 reserve averaging 20.6, excess correspondent balances 1.0, budget contribution +10.8 (quarterly flow, not average stock). Do not mix these measures in a single accounting bridge.

Existing release manifest conditional proxies Q2 74.5671 and Q3 87.4222 remain uncertified: blank provision assumed zero for diagnostics only, averaging convention and quarantined dates unresolved.

## Decomposition
Separate stock identity from change bridge. For matched dates, delta L = delta C - delta R + delta A - delta P. Autonomous factor bridge requires independently verified signed flows: budget, cash circulation, gold/FX transactions, government securities, reserve accounting and other factors. Avoid double counting; show unexplained residual. FX reserve valuation changes are not liquidity flows. CBU guidelines pp.76–77: https://cbu.uz/upload/medialibrary/027/MP-Guidelines_2022_2024.pdf#page=77.

## Institutional breaks
Reserve requirement base expansion from April 2025 and phased changes through 2030: https://cbu.uz/upload/medialibrary/8da/lfdrauhkrb0sxkwcvavv1jqre9s1l506/MMLR_2025Q4_eng.pdf#page=6. Verify exact effective dates and definitions before modelling.

## Implementation gates
1. Verify daily source column definitions, units, stock/flow distinction and blanks.
2. Implement pure accounting function and null propagation tests; reconcile official quarterly averages with documented averaging calendar and coverage.
3. Discover and validate autonomous factor sources; build signed flow bridge only for comparable periods.
4. Automate refresh, source-specific freshness and revisions per DATA_REFRESH_POLICY.md.
5. Add analytical-first dashboard with official versus derived labels, coverage, residual, and source links. Forecasting follows rolling-origin evaluation, not this accounting milestone.

Status: official definition and quarterly benchmarks verified, with a production
extraction adapter (`liquiditywatch/liquidity_review.py`, B04). On 2026-12-25 the
adapter discovered the seven English full reviews 2025Q1–2026Q3 on the official
archive, extracted 141 validated observations with page references and SHA-256
provenance, and reverified structural liquidity 2026Q1 55.4 (p.5), 2026Q2 74.4
(p.4) and 2026Q3 87.3 (p.4) trillion UZS as quarterly-average stocks. Fields not
stated in extractable quarterly form remain unavailable, never zero; conflicting
or arithmetically inconsistent extraction is quarantined.

## B09 implementation (2026-12-25)

`liquiditywatch/structural_liquidity.py` implements the identity as a pure,
independently testable function. Inputs must be validated outstanding stocks
on a common date in a common currency/unit; turnover, mismatched dates and
incompatible units/currencies are rejected. R is derived only as
R = C - (C - R) from the same-date correspondent balance and reserve
deviation; deviation-equals-balance days stay quarantined. Missing,
quarantined or under-review inputs return unavailable (null), never zero.

The daily series is published in the snapshot as `structural_liquidity`
(points with status and missing-reason codes), summarised in the release
manifest, registered as `derived:structural_liquidity` (under review:
blank-provision semantics unresolved), and shown in the liquidity view and
catalogue with CSV download in Uzbek, English and Russian. It is sparse by
construction and must not be read as continuous. Genuine CBU check on
2026-12-25: 740 attempted days (2024-01-03–2026-12-24, including 9
quarantined source rows), 352 numeric, 379 blank-provision unavailable,
9 quarantined; by year 231/248 numeric in 2024, 111/249 in 2025, 10/243
in 2026. Latest available: 2026-12-21, 109.719 trillion UZS. The quarterly
conditional proxy in diagnostics (blank provision treated as zero) remains
experimental and uncertified, separate from this identity. Reconciliation
of daily averages to official quarterly benchmarks is B10.
