# Programme 5.0 — Analytical Depth, Economic Interpretation, Dashboard Refinement

Baseline: main `2db395b`. Post-Programme-4 follow-up already landed by the
owner: daily bulletin discovery scheduled 08:17 UTC (`5888a67`, run
51985163548 validated the unchanged June 2026 workbook) and browser-regression
fixes (`db7e142`, `ebb9645`, run 51985252733 passed). Programme 5.0 therefore
does not re-claim those; the remaining safeguard gap is gating the
data-release build on the browser regression.

## Analytical depth (official sources only)

- **Interest-rate corridor**: ±2 pp around the policy rate from the
  2021-08-01 widening; floor = overnight deposit facility, ceiling =
  overnight REPO/FX-swap standing facilities
  (https://cbu.uz/en/monetary-policy/operations/about/). Corridor
  introduction and pre-widening width remain unverified from a primary
  source and stay unavailable — never back-filled. UZONIA 13.74% on
  2026-12-24 sits at position 0.44 of the 12–16% corridor.
- **CPI / real policy rate**: SIAT table 4689 (COICOP-2018, year-on-year
  index), exact-host fetcher with robots honoured. Nov 2026 inflation
  7.0% YoY; ex-post real policy rate 14 − 7.0 = **7.0 pp**, labelled
  backward-looking, not an expected real rate.
- **Bank depth**: CBU other-depository-corporations survey, discovered
  dynamically from the dks index, sector identity checked monthly
  (Feb 2013–1 Dec 2026, 167 months). Claims on other sectors are loans
  *and other financial claims* (CBU label), never relabelled pure loans.
  1 Dec 2026: claims 746.9 tn UZS, deposits 401.0 tn, claims/deposits
  **1.86×** (2.25× a year earlier); deposits +40.1% YoY, claims +16.2% YoY.
- **Still unavailable**: credit dollarization (no currency split in the
  bank survey), corridor before 2021-08-01, signed FX/gold flows. Blank
  provision is never zero; the narrow corroborated derived-zero layer is
  unchanged. No composite score.

## Interpretation layer

Five structured claims on the homepage (structural level, drivers +
residual, corridor position, real stance, claims/deposits) in Uzbek,
English and Russian, recomputed from the snapshot each release.
Classification: accounting description, not causal. Residuals and
uncertainty are published, not allocated.

## Dashboard refinement

Policy-stance cards for corridor/CPI/real rate/claims-to-deposits,
interpretation section after Drivers, corridor floor/ceiling toggleable
series on rate charts (from 2021-08-01 only), stale
"corridor unavailable" notes removed. Centred titles, no duplicated
headings, citations stay in methodology. Verified desktop 1440px and
mobile 390px in Ўзбекча/Özbekça/English/Русский: zero overflow, no page
errors; repository browser smoke passes.

## Deployment safeguards

- Release `validate()` recomputes Programme 4 and 5 sections and rejects
  bank-survey/CPI coverage regression before persistence; public monitor
  re-validates Programme 5 against the manifest.
- Source failure preserves the verified baseline for bank survey and CPI,
  exactly as for monetary aggregates; CBUSS remains unintegrated.
- **Owner workflow change still needed** (GitHub App cannot edit
  workflows): gate the data-release build on the browser regression.
  In `.github/workflows/release.yml`, inside job `build`, after the
  "Verify candidate package before persistence" step, ADD:

  ```yaml
      - name: Browser regression gate
        run: |
          pip install playwright
          python -m playwright install --with-deps chromium
          PYTHONPATH=.:tests python tests/dashboard_browser.py
  ```

  Nothing is replaced; the persist/deploy jobs already `need: build`, so
  a browser failure then blocks persistence and deployment.
