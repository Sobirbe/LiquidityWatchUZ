# Scenario simulator (B27)

Accounting simulation on the latest certified identity
`L = C − R + A − P` (2026-12-21: C 22.618, R 22.324,
A 109.536, P 0.111, L 109.719 trillion UZS). **Not an
econometric prediction, not an official forecast, not a causal
estimate.**

Channels, by identity:

- Fiscal/TSA spending from CBU accounts, CBU FX/gold purchases:
  correspondent balances and L rise one-for-one.
- Cash in circulation increase: drains correspondent balances
  and L one-for-one.
- Absorption / provision operations: reshuffle between excess
  `C − R` and net operations `A − P`; L unchanged by
  construction. The waterfall shows them as net-zero gross steps.
- Reserve-requirement ratios / averaging: the reservable base
  is not in the verified snapshot. ΔR is computed only from a
  labelled user-assumed base
  (`ΔR = averaging × Σ base × ratio / 100`, new minus old);
  without an assumed base the scenario is flagged partial and
  ΔR is excluded, never invented.
- Policy rate: no accounting effect on L. The UZONIA scenario
  uses a user-assumed pass-through coefficient plus an assumed
  spread shift; neither is estimated.

Presets: baseline; fiscal +10 tn; cash +5 tn; FX/gold +10 tn;
absorption +10 tn (reshuffle, ΔL 0); provision +10 tn
(reshuffle, ΔL 0); reserve NC 4→5% on an assumed 400 tn base
(ΔR +4 tn, ΔL −4 tn); policy +1 pp with assumed 0.8
pass-through (UZONIA 13.742→14.542%). Custom sliders/inputs are
bounded; infeasible negative components are flagged, not
clamped. Waterfall chart, component table, CSV and PNG
downloads in Uzbek (Cyrillic/Latin), English and Russian.
