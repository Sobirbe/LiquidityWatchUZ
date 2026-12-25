# Indicator comparisons (B18)

Descriptive matched-date comparison of two to four validated series
within one frequency, in the Research section. Correlation is
association, not a causal effect; nothing here is significance-tested
or an official CBU assessment.

## What can be compared

Only series already validated in the snapshot (plus the pinned
RemitWatch research input). In the 2026-12-25 snapshot the catalogue
has 66 available series:

- **Daily (25)** — UZONIA overnight/7/30/90/180-day rates and index,
  correspondent balances, reserve deviation (excess C−R), absorption
  and provision stocks, derived structural liquidity L, UZONIA–policy
  spread, implied reserve-averaging target, the effective policy rate,
  reserve-requirement parameters, and interbank deposit/REPO turnover
  by maturity bucket (flows).
- **Monthly (12)** — interbank deposit turnover (flow), outstanding
  (stock) and weighted rate (bulletin table 4.1.1, 2017-01–2026-06);
  inward remittances (USD million flow, pinned RemitWatch snapshot);
  monetary base, currency in circulation, central-government balances
  at the CBU, required-reserve balance, other-liabilities proxy and
  monetary-gold / net-foreign-asset valuation stocks (bulletin tables
  2.1/3.3, 2020-01–2026-07); policy-rate monthly calendar mean.
- **Quarterly (29)** — Money Market and Liquidity Review indicators
  (structural liquidity and components, operations outstanding,
  interbank turnover, budget/cash/securities contributions, gold
  purchases, FX intervention volume without direction, HHI, overnight
  share, UZONIA average) and top-3 concentration shares,
  2025-Q1–2026-Q3. Quarterly autonomous factors duplicate review
  values with sign/class labels (B11), so the review layer is the
  comparison source and no number is offered twice.

Explicitly **unavailable** (listed with reasons, never zero): corridor
bounds, inflation, the exchange rate, total bank deposits, total bank
loans, broad monetary aggregates M1/M2, signed FX interventions and
gross government spending. No validated series for these has been
ingested; the monetary base stock and the stated budget-operations
contribution are the available neighbours, not substitutes.

## Alignment rules

- Daily series match on exact calendar dates, monthly on exact
  calendar months, quarterly on exact quarters. Frequencies are never
  mixed in one comparison.
- The matched sample is the intersection of periods where every
  selected series is numeric. Blank or absent is missing, never zero.
  There is no interpolation and no forward-fill.
- Two labelled exceptions are definitional, not fills: the policy
  rate and reserve-requirement parameters are in force on every day of
  their interval and are shown as steps (disputed policy spans stay
  missing); the policy monthly mean requires the effective rate for
  every calendar day of the month.
- Monthly published-date stocks are keyed by publication month.
  Quarterly-average, cumulative-flow and end-period measures keep
  separate labels; stocks, flows, turnover and outstanding balances
  are never summed or converted into each other, and mixing classes
  shows a caution. Units are not converted (billion vs trillion UZS
  stays explicit).

## Transforms

Computed on the matched sample only:

- **Level** — original units, single axis, only when all selected
  units agree. Dual axes are never used; with mixed units the panel
  switches to index and says so.
- **Index** — `100 × x / x(base)`, base = first matched value; only
  when every base is positive (a negative or zero base, e.g. a signed
  contribution, makes the index unavailable and the panel shows the
  z-score instead, labelled).
- **Z-score** — `(x − mean) / sd` over the matched sample, population
  sd (divisor n).
- **Standardised** — `(x − min) / (max − min)` over the matched
  sample, range 0–1. Sample-dependent, like the z-score.

## Association

Pairwise Pearson and Spearman coefficients on matched levels (both are
invariant to the positive linear transforms above), always with the
matched count and per-series coverage. They are **not computed below
eight matched observations**, so quarterly comparisons over seven
review quarters show coverage and charts without a coefficient.
Trending levels can co-move without any direct link; the Research
section's change-based pairs remain the tool for month-to-month
transmission description.

Realised institutional breaks (B13) affecting a selected series are
annotated on the chart (toggleable) and listed with date precision;
annotation is not proof of a causal effect.

Downloads: chart CSV/PNG of the shown transformed series, plus a
matched-data CSV with raw values, transformed values, transform,
matched count, per-series sources and snapshot timestamp. The matched
table is accessible in the panel (latest 365 rows; full sample in the
CSV).

## Genuine-snapshot examples (2026-12-25, release lw-0343e139794854f69207)

- Daily default — structural liquidity, UZONIA, policy rate, index:
  matched n=352 certified days (2024-01-03–2026-12-21). Pearson /
  Spearman: L–UZONIA −0.244 / −0.716; L–policy −0.027 / −0.261;
  UZONIA–policy 0.502 / 0.530. Association only: L is sparse
  (certified days) and trending, so level coefficients are descriptive.
- Monthly default — monetary base, currency in circulation,
  remittances, index: matched n=79 (2020-01–2026-07). Pearson /
  Spearman: base–cash 0.984 / 0.966; base–remittances 0.758 / 0.809;
  cash–remittances 0.737 / 0.790.
- Quarterly default — structural liquidity, interbank turnover,
  borrow top-3, index: matched n=7 (2025-Q1–2026-Q3); coefficients
  not computed (n<8).

Validation: the snapshot `comparisons` catalogue, defaults and
summary are recomputed from the snapshot in release validation
(`validate_comparisons`), summarised in the release manifest, checked
by the public monitor, and registered as
`derived:indicator_comparisons` (registry 88 → 89).
