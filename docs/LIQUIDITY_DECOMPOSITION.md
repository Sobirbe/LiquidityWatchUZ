# Liquidity change decomposition (B12)

The stock identity (B09) and its change are separate objects:

```
L(t) = C(t) - R(t) + A(t) - P(t)
dL   = dC - dR + dA - dP
```

`liquiditywatch/liquidity_decomposition.py` publishes three layers in
every snapshot (`liquidity_decomposition`), summarised in the release
manifest, registered as `derived:liquidity_change_decomposition`, and
shown in the liquidity view (waterfall with quarter selector, account
table, daily endpoint table, CSV) in Uzbek, English and Russian.

## Layer 1 — quarterly-average identity change

Official review averages give L, excess correspondent liquidity
(C − R) and the net monetary policy position (A − P), so

```
dL = d(C - R) + d(A - P) + identity residual
```

The residual is published, never absorbed: official values are
rounded to 0.1 trillion UZS, so |residual| ≤ 0.15 is
`exact_within_official_rounding`. Where correspondent balances are
published (2026Q2 onward), dC and −dR are split out. Where a
component is not published (excess in 2026Q1), the residual is
unavailable, not zero.

Genuine check 2026-12-25 (trillion UZS): 2025Q2 dL +5.7 =
−1.1 + 6.8 (residual 0.0); 2025Q3 −4.9 = −0.7 − 4.1 (−0.1);
2025Q4 +10.6 = +0.3 + 10.2 (+0.1); 2026Q1 +23.4, excess
unpublished; 2026Q2 +19.0, excess change unavailable;
2026Q3 +12.9 = −0.8 + 13.4 with residual **+0.3**
(`official_inconsistency_unresolved`: excess 1.0 + net 86.0 = 87.0
against L 87.3 in the review itself).

## Layer 2 — autonomous signed-flow account (partial)

Only CBU-stated signed contributions (B11 `observed_contribution`)
enter: budget operations **total**, cash circulation, and the
government-securities net impact. Guards reject, with tests:

- budget total together with its components (TSA, UFRD,
  agricultural fund) — components are a memo breakdown; the
  total-minus-components difference is published (0.0 in most
  quarters, +0.2 in 2025Q2 and −0.5 in 2025Q4 where a component is
  not stated, +0.4 in 2026Q3);
- gross securities issuance, unsigned FX volume, gold purchases,
  stocks, valuation stocks and proxies — none carries a signed
  contribution;
- duplicate factors.

Accounting relationship: autonomous injections change correspondent
balances and therefore L itself, except insofar as R changes.
Absorption/provision reshuffle liquidity between (C − R) and
(A − P) and do not by themselves change L, so the account is
compared with dL, never added to d(A − P).

Completeness is partial in every quarter: signed FX flow and the
gold-net (purchases minus FX sterilisation) channel are unavailable,
and the securities net impact is stated only for 2025Q2–2026Q1.
Identified totals and residuals against the change in the
quarterly-average L (trillion UZS): 2025Q1 identified 20.6 (no
previous quarter); 2025Q2 13.4, residual −7.7; 2025Q3 9.0, −13.9;
2025Q4 26.0, −15.4; 2026Q1 18.687, +4.7; 2026Q2 39.0, −20.0;
2026Q3 10.6, +2.3. The residual includes timing (flows move the
end-quarter stock fully but the quarterly average only partly),
unavailable signed channels, reserve-requirement change and
rounding. It is published, not explained away. A certified
endpoint comparison (last certified day of each quarter) is given
alongside, labelled sparse.

## Layer 3 — certified daily endpoint change

Between two dates where the B09 identity is available,
dL = dC − dR + dA − dP exactly from the published daily stocks.
Precomputed pairs: latest certified vs previous certified, vs
certified at least 90 / 365 days earlier, and last-certified-day
quarter pairs. Blank-provision days cannot be endpoints; no daily
autonomous estimates are fabricated.

Genuine check 2026-12-25: latest certified 2026-12-21 vs
2025-12-18 (365d pair) dL +67.486 = dC +5.070, −dR −5.597,
dA +68.024, −dP −0.011 trillion UZS, residual 0. The build-up is
absorption-led in identity terms: autonomous injections were
sterilised into CBU deposit operations while excess correspondent
liquidity stayed near 1–2 trillion.

## Validation

Release validation recomputes the decomposition from snapshot
inputs and rejects tampering and quarter-coverage regression; the
public monitor checks the manifest summary, quarter coverage,
budget double-counting and identified totals on the live bundle.

## B16 interactive contribution waterfall

The liquidity view renders each layer as a true cumulative waterfall
(start level, floating signed steps with dashed connectors, hatched
residual, end level), not bars from zero:

- **Quarterly identity** — quarter selector; 2026-Q3 bridges
  74.4 → −0.8 → +13.4 → +0.3 residual → 87.3 trillion UZS, with the
  residual labelled an unresolved official inconsistency. In
  2026-Q1/Q2 the excess component is unpublished, so the bridge is
  visibly broken: unavailable steps are dashed placeholders, later
  cumulative levels are unknown, and nothing is entered as zero.
- **Autonomous flow account** — identified signed contributions and
  the residual bridge start to end; unavailable signed channels
  (securities net impact when unstated, signed FX, gold-net) are
  memo placeholders after the residual, completeness shown (2/3 in
  2026-Q3). The cumulative can overshoot the end level because flows
  move the end-quarter stock fully but the quarterly average only
  partly; that is shown, not smoothed away.
- **Certified daily endpoints** — custom start/end selectors list
  only the 352 certified identity dates; ΔC, −ΔR, ΔA, −ΔP bridge
  exactly (2025-12-18 → 2026-12-21: 42.23 +5.07 −5.60 +68.02
  −0.01 = 109.72 trillion UZS).

The waterfall model (`build_waterfall`/`daily_waterfall`, snapshot
schema 2) is recomputed and validated in every release; the public
monitor re-checks cumulative arithmetic, broken bridges and
certified-stock identities on the live bundle. Bars are focusable
(keyboard/touch/hover detail line), signed value labels mean colour
is never the only encoding, an accessible step/cumulative/status
table mirrors the chart, and the selected waterfall downloads as
CSV/PNG alongside the full decomposition CSV. Uzbek Latin/Cyrillic,
English and Russian; mobile scrolls the chart inside its panel
without page overflow.
