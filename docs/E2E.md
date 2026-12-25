# End-to-end verification (B31)

Pipeline: official CBU sources → discovery → acquisition (robots, bounded,
type-checked) → parsing/validation → SQLite → derived payloads → verified
atomic release package → frontend render. Production is never written by
the audit; the candidate is built in a temp root against the live baseline.

```sh
curl -fsSL -o baseline-snapshot.json https://sobirbe.github.io/LiquidityWatchUZ/snapshot.json
python -m liquiditywatch.release --output /tmp/candidate --previous baseline-snapshot.json
python -m liquiditywatch.e2e_audit /tmp/candidate --baseline baseline-snapshot.json
```

## Genuine run, 2026-12-25 evening (local, read-only vs production)

- Baseline: live B18 release `lw-2c94f07638f0c028d0b4`
  (snapshot SHA-256 `ec981044…a962`, 1,238,137 bytes).
- Full build: **4m10s**, exit 0. Candidate release
  `lw-afc694a163d1524de9a7` generated 2026-12-25T17:19:11Z,
  previous-release chain anchored to the baseline, revision log all-zero
  (no new/revised observations vs live), sample matches **50/50**.
- Daily sources genuine: UZONIA 1,240 dates (2022-01-05–2026-12-24),
  deposits 738, REPO 734, aggregate 731; all through 2026-12-24.
  Bulletin discovery: 36 editions, latest H1 2026, workbook SHA-256
  `e12226c7…61e6`, change `unchanged`, 0 quarantined. History 114 months /
  342 cells, 0 conflicts. Liquidity reviews: 7 editions, 154 observations.
  CBUSS probe: `unavailable`, bulletin fallback preserved.
- Candidate package: snapshot 1,860,294 B (`7c8d03f6…8a96`),
  index 2,192,271 B (`8e3f03af…a2b3a`), release.json 73,743 B.
  Counts: 21 series / 16,594 points, registry 96 (names_missing 0),
  concentration 7 quarters, commentary 13 claims, forecasts published 6,
  downloads 20,238 observations (4,362 missing, blank+flagged).
- `e2e_audit` stages all passed in 26.4 s: verify_package 0.05 s,
  public-monitor bundle check 0.04 s, release validate/recompute 22.8 s,
  downloads build 1.7 s, downloads validate/reopen 1.8 s.
- Frontend render of the candidate (Chromium, file): 8 home sections,
  7 nav tabs, UZONIA 13.74 / policy 14 / spread −0.26, structural
  109.72 tn (2026-12-21, 352/740), quarterly 87.3 tn; all four
  languages/scripts render; mobile 390px overflow 0; no page errors.
  Desktop/mobile screenshots inspected.
- Simulated failures (unit): tampered package rejected at hash stage,
  wrong-baseline chain rejected, hash-valid but analytically incomplete
  package refused by recompute stage. Source-failure preservation is
  covered in B32 chaos tests.
