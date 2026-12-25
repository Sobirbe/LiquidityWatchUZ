# Daily source definitions — B08 verification (2026-12-25)

Verified against the original CBU pages, the UZONIA methodology
(Board decision 18/1, 2025-07-25), the reserve-requirements page and the
Money Market and Liquidity Reviews. Machine-readable records live in
`liquiditywatch/daily_definitions.py` and ride in the indicator registry
(`definition_verification`) in every snapshot; the release manifest
carries `diagnostics.daily_definition_audit` counts.

## Definition table

| Series | Measure | Stock/flow | Currency/unit | Status |
|---|---|---|---|---|
| UZONIA | Trimmed volume-weighted overnight rate; REPO-based since 2025-08-01, deposit-based before; fallbacks below 500 bn UZS / 5 trades | rate | UZS, percent | verified |
| UZONIA 7/30/90/180d | Backward-looking compounded yield of daily UZONIA | rate | UZS, percent | verified |
| UZONIA index | Capitalisation from 2022-01-05 = 100, actual/365 | index | UZS, index | verified |
| Interbank deposits, 4 maturity buckets | Turnover concluded on the day | flow | UZS, bn UZS | verified; blank meaning unresolved |
| Interbank REPO, 4 maturity buckets | Turnover concluded on the day | flow | UZS, bn UZS | verified; blank meaning unresolved |
| Correspondent accounts | Total national-currency balance at CBU (includes averaged required reserves) | stock | UZS, bn UZS | verified |
| Reserve deviation | Correspondent balances − reserve-averaging amount; can be negative; not total required reserves, not the structural surplus | stock (deviation) | UZS, bn UZS | verified |
| Absorption | Outstanding balance of CBU liquidity-absorbing operations | stock | UZS, bn UZS | verified |
| Provision | Outstanding balance of CBU liquidity-providing operations | stock | UZS, bn UZS | verified; blank meaning unresolved |

Observation date is the transaction/balance date. UZONIA is published by
10:00 the next business day; the other daily tables update the following
morning. Weekend/holiday UZONIA rows carry the last business day's rate.

## Evidence and findings

- **Units are not labelled on the daily pages.** Billion UZS is verified
  by magnitude: 2026Q2 daily means (correspondent 20.1, deviation 1.12,
  absorption 73.5 trln UZS) against the review's quarterly averages
  (21, 1.8 excess, 72.6–73 net absorbing); differences reflect averaging
  convention and missing/quarantined days, investigated in B10.
- **No numeric zeros.** Across all 18 daily series (UZONIA 2022–2026,
  others 2024–2026) the exports contain zero cells with value 0. Blank
  is the only "none" representation and CBU publishes no blank
  convention, so blank remains missing, never zero.
- **Term-UZONIA blanks are warm-up only** (first 5/22/60/122
  observations for 7/30/90/180-day), verified positionally.
- **Whole-market blank days exist while the other market trades**
  (deposits blank 9 days incl. 2026-12-23 with REPO turnover 1,913 bn;
  REPO blank 2026-12-02 with deposit turnover 1,080 bn). Consistent
  with no transactions, not proof of it.
- **Identical deposit/REPO rows: 8 days** (2025-06-24, 2025-06-25,
  2025-08-20, 2025-08-21, 2026-02-26, 2026-06-11, 2026-06-18,
  2026-06-23), including identical decimal values (e.g. 1801.5/702.9).
  Suspect copying; which market is correct cannot be established.
  Values are preserved and flagged `suspect_unresolved_not_corrected`;
  turnover sums over those days are not certified.
- **Quarantined rows:** reserve deviation equals the correspondent
  balance on 9 days (2025-09-29; 2026-05-07/08/12/13/14/15/18/19),
  implying a zero averaging requirement — source errors, excluded at
  parse time. REPO 2024-01-03/04 conflicting duplicates quarantined.
  One deposit row dated 16.01.1900 quarantined as out of coverage.
  UZONIA has 42 exact-duplicate warnings, no conflicts.
- **Provision blanks:** numeric on 352 of 731 days (2024: 231, 2025:
  111, 2026: 10), blank otherwise while absorption is always numeric.
  Consistent with minimal provision demand in a structural surplus,
  but not stated by CBU; blank provision blocks the structural
  identity (B09) for that day instead of entering as zero. Identity
  inputs: C usable, C−R usable with quarantined days, A usable,
  P under review (blank semantics).
- **Reserve averaging ≠ required reserves.** Required reserves are
  formed only in national currency; the averaged part is held on
  correspondent accounts (averaging ratio 1.0 from 2026-07-01; 0.8
  before 2024-07-01). The implied target (correspondent − deviation,
  observed range 11.3–22.3 trln UZS) is the averaging amount, not
  total required reserves in periods with ratio below 1.

## Guards

`check_combination()` refuses sums mixing stocks with flows, currencies
or units, and any series without a verified definition. The conditional
surplus proxy in diagnostics explicitly flags
`blank_provision_treated_as_zero` and remains uncertified.
