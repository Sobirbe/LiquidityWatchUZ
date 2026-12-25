# Historical liquidity regimes (B17)

LiquidityWatch descriptive rule-based classification. It is **not** an
official CBU assessment, not a latent-state estimate, and not evidence
that any institutional break caused a regime change.

## Layers

1. **Certified daily days** — only days where the structural identity
   `L = C − R + A − P` is computable from validated same-date stocks.
   Blank provision blocks the day; it is never zero-filled.
2. **Monthly available-day means** — classified only with at least 10
   certified days and at least 50% coverage of attempted days. The mean
   is over available days, not a calendar average. Months below the
   floor are `insufficient_coverage` or `unavailable`, never classified.
3. **Official quarterly averages** — CBU review structural liquidity,
   with composition from the published excess component where available
   (2026-Q1 excess is unpublished, so composition is unavailable while
   the level state is surplus).

## Rules

With `L = excess (C−R) + net operations (A−P)` in trillion UZS:

- `deficit`: L < −2
- `near_balanced`: |L| ≤ 2
- otherwise surplus, split by accounting composition:
  - `surplus_offsetting`: either component negative;
  - `surplus_absorption_led`: net operations ≥ 50% of L;
  - `surplus_excess_led`: otherwise.

The 2 trillion band is an operational descriptive threshold, about the
sample median daily excess. Sensitivity to 0/1/2/5 trillion bands is
published in the snapshot and dashboard; monthly labels are unchanged
for 0–2 trillion bands and change only at 5 trillion in the current
sample. The 50% split is accounting majority, not an estimated
parameter. With seven official quarters, no latent-state model is
fitted — that would be overfitting.

Funding-pressure overlays are separate flags, never part of the label:
UZONIA–policy spread above +0.5pp (a quarter of the ±2pp corridor),
negative excess share, and quarterly top-three borrowing concentration
at or above 70%.

## Current sample (2026-12-25 snapshot)

- Daily: 352 certified days — absorption-led 259, near-balanced 32,
  offsetting 31, excess-led 30, deficit 0 at the 2 trillion band
  (10 deficit days at a zero band).
- Monthly: 17 eligible months — absorption-led 15, excess-led 2
  (2024-04–2024-05). Regime periods: 2024-01–2024-03 absorption-led,
  2024-04–2024-05 excess-led, 2024-06–2025-03 absorption-led, then
  isolated eligible months 2025-05 and 2025-07 separated by
  insufficient-coverage gaps. No monthly regime is claimed after
  2025-07 because certified coverage collapses.
- Quarterly official: absorption-led in 6 of 7 quarters;
  2026-Q1 composition unavailable. Latest quarter 2026-Q3:
  absorption-led, L 87.3 trillion UZS.
- Break comparison lists realised breaks inside the eligible monthly
  window (reserve reform 2024-07-01, reserve-base reform start
  2025-04-01) as co-occurrence only, with no causal claim.
