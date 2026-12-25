# Independent live verification (B33)

Checked 2026-12-25 evening local, independently of GitHub Actions status:
live files fetched from https://sobirbe.github.io/LiquidityWatchUZ/ and
compared with a fresh genuine CBU build (B31 candidate) and official
source values.

## Live package

- Release `lw-2c94f07638f0c028d0b4` (B18), generated
  2026-12-25T15:46:52Z, previous `lw-0343e139794854f69207`.
- Hashes: snapshot `ec981044…a962` (1,238,137 B), index `9ebbfc50…adef`
  (1,492,677 B), release.json `53597f6a…0616`; manifest hashes match,
  `verify_package` and public-monitor `check_bundle` pass.
- Freshness/coverage: daily through 2026-12-24 (all four sources),
  monthly through 2026-06-01, sample matches 50/50, 21 series.

## Against official sources (via B31 genuine rebuild)

- Every live series point is identical to the fresh CBU rebuild
  (0 differing series; revision log all-zero).
- Spot values: UZONIA 2026-12-24 = 13.7419%, policy 14.0% (interval from
  2025-03-24), correspondent 46,009 bn UZS, absorption 89,413 bn UZS,
  provision blank (missing, not zero) 2026-12-22–24. Units: rates percent,
  balances billion UZS, structural liquidity trillion UZS in UI.
- Bulletin workbook SHA-256 unchanged `e12226c7…61e6`; reviews 7 editions.

## Frontend / downloads / labels

- Live index rendered in Chromium: 8 home sections, 7 nav tabs, all four
  languages/scripts, mobile 390px overflow 0, no page errors.
- Download bundle built from the live snapshot validates/reopens
  (13 files, 20,145 observations, 4,362 missing blank+flagged).
- Forecast labels: live (pre-B26) publishes no forecast — outlook is
  explicitly unavailable; candidate stack labels projections
  `model_projection_not_official`. No forecast is presented as official
  in either.
- Known live limitation: registry 89 indicators with `names_missing` 62
  (pre-B19 i18n). Fixed in the local B19–B32 stack (registry 96,
  names_missing 0); becomes live only when Sobir approves the push.
