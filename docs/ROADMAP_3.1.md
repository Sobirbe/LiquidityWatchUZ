# Roadmap 3.1 — Uzbekistan-first monetary intelligence

2026-12-24 — Preliminary documentation audit; no production changes.

## Preserve
Existing Python/SQLite ingestion, public-data verified snapshots, release and health workflows, historical explorer, language options, descriptive research and source provenance. Markets in Vitro is a presentation and analytical reference, not a source of US-specific formulas.

## Documented baseline (PROJECT_PROGRESS.md; not independently rerun)
| Series | Documented coverage | Constraint |
|---|---|---|
| UZONIA | 2022-01-05 onward | Verify methodology regimes |
| Daily deposits and aggregate liquidity | 2024-01-03 onward | Blank semantics unresolved |
| Daily repo | 2024-01-05 onward | Earlier conflicting dates |
| Monthly interbank deposits | 2017-01–2026-06 | Bulletin reconciliation outstanding |
| Policy rates | 1994–2026 | Four disputed spans excluded |
| Top-three concentration | 2025Q1–2026Q3 | No bilateral reconstruction |
| Inward transfers | 2019-01–2026-09 | Pinned reviewed snapshot |

## Gates
- 3.1.0: finish code, test and manifest inspection; documentation review complete only.
- 3.1.1: inventory CBU and CBUSS exports, metadata, frequencies, dates, units and revisions; verify direct CBUSS access. Prioritize reserve balances, monetary operations, policy corridor, fiscal deposits, bank ownership, credit, deposits, FX and inflation. Do not duplicate RemitWatch.
- 3.1.2–3: verify institutional definitions and structural breaks against official releases; reconcile quarterly totals, missing dates and blank conventions; record publication lags.
- 3.1.4–5: implement official liquidity accounting and separate quantity, price and distribution diagnostics; no universal index until validated.
- 3.1.6–11: fiscal, ownership, dollarization, credit, remittance and policy transmission analyses only where data support them.
- 3.1.12–15: benchmark forecasts using rolling-origin evaluation, release-aware inputs and uncertainty intervals; publish independent indices and scenarios only after validation. Short histories constrain complexity.
- 3.1.16–19: analytical-first UI, automated monthly/quarterly collection, publications, independent review and release.

## Progress / next action
Repository README and existing progress log reviewed. No tests rerun, no fresh source downloads or CBUSS verification performed. Next: inspect actual source registry and persisted release manifest, then build verified indicator inventory. Existing unresolved QA issues remain open. No synthetic data or unvalidated model outputs may enter production.
