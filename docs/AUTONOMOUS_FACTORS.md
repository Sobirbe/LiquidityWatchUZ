# Autonomous liquidity factors (B11)

The factor database classifies every series before use. Only
`observed_contribution` factors — where the Central Bank itself states
a signed liquidity contribution — carry a
`signed_liquidity_contribution`. Gross flows (gold purchases,
government-securities issuance, budget-organization deposits placed),
the unsigned FX net-intervention volume, stocks, valuation stocks and
the labelled proxy never do.

## Coverage (genuine check, 2026-12-25)

- Quarterly review contributions/flows, 2025Q1–2026Q3: budget
  operations and Treasury Single Account (7 each), cash contribution
  (7), agricultural fund (6), UFRD (4), government-securities net
  impact (4), issuance (7), outstanding (5), budget-organization
  term deposits placed (4), gold purchases and FX net-intervention
  volume (2025Q1–Q2 only; later reviews do not state them in
  extractable form).
- Monthly bulletin stocks (tables 2.1 and 3.3 of the latest validated
  workbook), 2020-01-01 to 2026-07-01, 79 observations each: central
  government balances at the CBU (120.739 trln UZS latest), currency
  in circulation (87.835), required-reserve balance (20.270),
  monetary base (116.092), monetary gold valuation stock (672.477),
  net foreign assets valuation stock (764.484), and the proxy stock
  of other CBU liabilities to banks (76.656).
- Reserve-requirement parameters: national currency 4% throughout;
  foreign currency 14% (2024-07-01), 10.5% (2025-04-01), 9.5%
  (2025-10-01), 8.5% (2026-01-01), 7% (2026-07-01); averaging ratio
  1.0. The reviewed schedule is checked against the live CBU page
  each release; a mismatch marks the parameters under review.

## Rules

- Government expenditure is not assumed to create bank liquidity.
  Only documented channels are recorded: Treasury Single Account and
  budget accounts at the CBU, budget-organization deposits at banks,
  and securities issuance/redemption/coupons as CBU reports them.
- Monetary gold and net foreign assets are valuation stocks.
  Revaluation is not a liquidity flow and is never differenced into
  purchases or interventions.
- Blank workbook component cells (claims on central government;
  reserve account once the averaging ratio reaches 1) are checked
  through the accounting identity without publishing invented zeros.
- Unavailable factors (gross spending/receipts, TSA/UFRD/agricultural
  fund balances, gross redemption plus coupons, signed FX flow,
  reserve-base inclusion schedule) stay explicitly unavailable,
  never zero, until a validated official source is found.
- A workbook or reserve-page failure preserves the verified baseline
  monthly stocks and records the failure in the release audit.
