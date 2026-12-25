# Forecast publication (B26)

LiquidityWatch publishes a **model projection, not an official
Central Bank statistic or forecast**, only for cells that passed
every earlier gate:

- B22 feasibility: `go_research`;
- B25 rolling-origin backtest: `eligible_for_b26` (chosen method,
  validated 80% interval coverage);
- B26 suppression rules (stated in advance in
  `liquiditywatch/forecast_publication.py`): origin no older than
  7 calendar days at release, at least 30 past errors, backtest
  80% coverage in [0.65, 0.95], 50% coverage in [0.25, 0.75],
  mean 80% width at most 6× MAE, recent-half MAE at most twice
  the earlier half.

Genuine 2026-12-24 origin: six published cells —
correspondent balances, UZONIA and the UZONIA–policy spread at
7/30 days, benchmark retained in every cell (moving average /
SES). The four conditional complex-model selections (absorption
ARDL, currency SARIMA ×2, weighted-rate ARIMA) are listed as
research-only and never shown as headline projections. Daily
structural liquidity, provision and quarterly targets stay
unavailable (B22 no-go); blank provision is never zero.

Central values are the chosen benchmark fitted on all data up to
the origin. Horizons are observation steps (7d = 5, 30d = 21
published daily observations); the estimated target date adds
that many Monday–Friday business days, and Uzbek public holidays
may shift the step-th published observation later. 50/80/95%
bands are conformal quantiles of the chosen method's past
rolling-origin errors known by the origin. Each cell records
origin, training window, backtest MAE/coverage, input SHA-256
and the `model_projection_not_official` label.

Limitations: pseudo-real-time backtest basis (no vintage
archive); correspondent balances spike at year-end, so the
moving-average central value sits far below the last observation
— the bands, not the point, carry the information.
