# Rolling-origin backtest (B25)

No forecast is published. B25 evaluates the B23 benchmarks and B24
advanced models chronologically and decides, under a rule stated
before results, whether any complex model may replace a benchmark.
Publication with intervals is B26.

## Protocol

- Expanding window, chronological origins every 5 daily
  observations / every month; minimum train daily 250 / monthly 36;
  exact B22 horizon steps (daily 5/21/63 ≈ 7/30/90 calendar days,
  monthly 1/3/6); missing actuals skipped, blank never zero.
- No look-ahead: fits use only data up to the origin, order/
  parameter selection inside each training window, conformal
  intervals (50/80/95%) use only past errors whose actuals were
  known by the origin (minimum 30). Future-perturbation invariance
  is unit-tested.
- Advanced models refit every 8 daily origins (40 observations) /
  3 monthly origins; benchmarks every origin. Monthly cross-series
  predictors carry a one-month embargo for bulletin lag.
- Pseudo-real-time on final revised data: no vintage archive is
  stored, so revised data is never presented as known at the
  origin. This flatters all methods, benchmarks included.
- Metrics per target/horizon/method: MAE, RMSE, MASE (seasonal-naive
  denominator), bias, directional accuracy, interval coverage and
  80% width, origin counts and unavailable counts. Champion
  benchmark = lowest-MAE benchmark on near-full coverage
  (multiplicity caveat: the champion is chosen on the same
  backtest, which biases comparisons against complex models — a
  conservative direction).
- Uncertainty: Diebold–Mariano with Newey–West HAC (lag from
  horizon overlap) for every advanced model vs champion; circular
  block-bootstrap 90% MAE-ratio interval (500 reps, block from
  horizon overlap) for the best advanced model; half-sample and
  break-split (daily 2025-08-01, monthly 2025-04) MAE ratios.

## Selection rule (pre-stated)

A complex model is selected only if on common origins vs the
champion: MAE ratio ≤ 0.97, RMSE ratio ≤ 1.02, DM p < 0.10 or
bootstrap CI below 1, both half-sample MAE ratios ≤ 1.05, and
n ≥ 30. Otherwise the benchmark is retained. B26 eligibility
additionally requires a B22 go-research decision and sane 80%
interval coverage (0.65–0.95, n ≥ 20).

## Genuine result, snapshot 2026-12-25

16 targets, 672 method×horizon rows, 48 target×horizon selections:
**benchmark retained in 44, complex model selected in 4** — all
four conditional/research-only. All six go-research cells retain a
benchmark and are eligible for B26.

Go-research cells (MAE in target units; champion → best advanced):

| Target | Horizon | Champion (MAE) | Best advanced (MAE) | MAE ratio | DM p | 80% coverage (chosen) | Origins |
|---|---|---|---|---:|---:|---:|---:|
| Correspondent (bn UZS) | 7d | moving_average 1610.6 | ardl 1619.9 | 1.000 | 1.000 | 75.9% (n=54) | 84 |
| Correspondent | 30d | moving_average 1760.9 | ardl 1788.8 | 1.032 | 0.640 | 74.0% (n=50) | 84 |
| UZONIA (pp) | 7d | moving_average 0.199 | arima 0.216 | 1.088 | 0.397 | 84.0% (n=156) | 186 |
| UZONIA | 30d | ses 0.282 | arima 0.292 | 1.036 | 0.229 | 78.9% (n=152) | 186 |
| Spread (pp) | 7d | moving_average 0.182 | arima 0.205 | 1.125 | 0.147 | 71.8% (n=156) | 186 |
| Spread | 30d | ses 0.254 | ets_damped 0.257 | 1.011 | 0.467 | 78.3% (n=152) | 186 |

Complex models selected (conditional targets, research only):
absorption 7d ARDL (ratio 0.864, DM p=0.040, halves 0.879/0.858);
currency in circulation 1m SARIMA (0.596, p=0.002) and 3m SARIMA
(0.578, p=0.002); historical weighted rate 3m ARIMA (0.933,
p=0.039). Near-misses failing statistical support include
absorption 30d/90d ARDL (0.885/0.883, DM p=0.158/0.416),
reserve-deviation 30d ARDL (0.908, p=0.275) and monetary base 1m
SARIMA (0.811, p=0.202, halves 1.104/0.487 — unstable).

Losers are instructive: advanced models are systematically worse
for turnover (ratios 1.02–1.15), remittances (1.04–1.60; seasonal
naive champion at 6m), implied reserve target at 7d (1.229) and
UZONIA/spread at 90d (1.112/0.978, conditional). Interval coverage
is poor where levels trend hard (absorption 90d chosen coverage
26.2%) — exactly why conditional targets stay research-only and
B26 must suppress unreliable intervals.

Build cost on the genuine snapshot is ~15 s; release validation
recomputes the backtest, so a release build carries roughly twice
that. No current-origin future values are published.
