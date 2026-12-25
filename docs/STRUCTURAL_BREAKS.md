# Institutional structural-break registry (B13)

`liquiditywatch/structural_breaks.py` records reviewed institutional changes
that can shift the level, definition or interpretation of LiquidityWatch
series: FX liberalisation, the inflation-targeting/policy-rate framework,
the interest-rate corridor, UZONIA methodology, reserve-requirement and
averaging reforms, banking reform, absorption-instrument changes and the
CBUSS statistical platform.

Rules:

- Every record cites an official `cbu.uz` or `lex.uz` source with URL,
  SHA-256 of the fetched page/PDF and retrieval date. No other host passes
  validation.
- Announcement and effective dates are separate fields. Date precision is
  explicit (`day`, `month`, `year`, `period`, `unknown`) and is never
  silently promoted: CBUSS is `2026-09`, not an invented day.
- A future/scheduled step (reserve-base expansion toward 2030) is
  `scheduled`, carries no dummy/sample-split use, and validation rejects a
  future break marked realised.
- Unresolved items stay in the registry as `unresolved` with no chart or
  model use — currently the original introduction date of the
  interest-rate corridor, for which no primary official source was found.
  Secondary claims (for example a 15%→20% reserve-base scope step in
  2026Q1, or the exact 2017-09-05 FX-liberalisation effective date) are
  recorded in `uncertainty`, not encoded as fact.
- `model_use` flags are guidance for testing, not evidence of a statistical
  break. `annotation_only` records are chart/interpretation context.
  Definition changes (UZONIA deposit→REPO base, 2025-08-01) are dummy and
  sample-split candidates because pre/post values are not homogeneous.
- Affected indicator IDs must exist in the indicator registry; each
  registry entry lists its `structural_break_ids`. Removing a previously
  published break fails release validation (coverage regression).

The dashboard shows toggleable break annotations on the policy/UZONIA and
liquidity charts (realised, annotation-flagged breaks only; scheduled and
unresolved records never annotate), a timeline table under
Data & methodology → Institutional breaks, and a full CSV download with
sources, hashes, mechanism, uncertainty and model-use flags.
