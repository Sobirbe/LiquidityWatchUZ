# Forecast models (B24)

No forecast is published. B24 specifies and estimates advanced
models for the B22 go/conditional targets only; whether any of them
beats the B23 benchmarks is decided by the B25 rolling-origin
backtest, and a published forecast stays no-go until B26 interval
validation. Certified daily structural liquidity, provision and all
quarterly targets remain no-go and are not modelled.

## Families evaluated

| Family | Implementation | Verdict |
|---|---|---|
| ARIMA | ARIMA(p,d,0), p 1–3, d 0–1 by BIC inside training; MA terms omitted for parsimony and pure-Python estimation stability | accepted (research-only for conditional targets) |
| SARIMA | AR(p) + seasonal AR lag (daily 5, monthly 12), p 1–2, d by BIC | accepted |
| Dynamic regression / ARDL | Direct multi-step per horizon: change over the horizon on own recent changes, lagged origin-known predictors, origin calendar features, B13 break dummies; ridge λ=10 on standardised regressors | accepted where validated predictors exist; rejected for remittances (no validated FX/income predictor) |
| VAR / BVAR | VAR(1) in differences, ridge (BVAR-style) shrinkage, complete contemporaneous systems only: daily correspondent/absorption/deviation/UZONIA, monthly base/currency/government/required-reserve | accepted inside systems; rejected elsewhere (timing mismatch / no complete system) |
| State-space | Kalman local linear trend, variance ratios by Gaussian log-likelihood inside training | accepted |
| ETS | Damped Holt trend, α/β/φ by one-step SSE inside training | accepted |
| Nonlinear ML | Boosting/forests/neural nets | **rejected**: daily usable origins are a few hundred with institutional breaks, monthly n=79–114, no out-of-sample justification; ridge ARDL covers regularised linear learning |

statsmodels is not a dependency and none was added; estimation is
pure Python. All order/parameter selection happens inside the
training window handed to the fit, so future data cannot change a
fitted model (tested).

## Predictors and leakage rules

Predictors are lagged values known at the forecast origin plus
deterministic calendar features of the origin (weekday/month-end
daily; month harmonics/December monthly — calendar month-end is a
labelled proxy for the unpublished reserve-maintenance calendar).
The policy rate enters only as its level known at the origin;
future policy decisions, FX interventions and fiscal flows are
unknown and never used or proxied. Break dummies come only from
B13 records flagged dummy-usable, realised and day-precise (e.g.
UZONIA REPO base 2025-08-01). The implied reserve target is kept
out of the daily VAR because correspondent = deviation + implied
target exactly.

Transformations: ARIMA/SARIMA levels-or-differences by BIC; ARDL
direct change over each horizon (pp for rates, bn/trillion UZS for
stocks/turnover); VAR differences cumulated back to levels;
state-space/ETS levels. Blank cells stay missing: complete-case
rows only, never zero-filled.

## Genuine result, snapshot 2026-12-25 (release lw-2c94f07638f0c028d0b4)

16 targets modelled, 16 excluded (no-go/not-a-target/unavailable),
87 of 96 target×model specifications estimated on the full sample;
the 9 unavailable are VAR outside its systems (8) and ARDL for
remittances (1), matching the family verdicts. Full-sample selected
orders are descriptive only — e.g. correspondent ARIMA(1,0) despite
the B22 ADF non-rejection, UZONIA ARIMA(2,0), spread ARIMA(3,0),
absorption/implied-target ARIMA(1,1), monthly stocks mostly
ARIMA(1,1). Residual RMSE/lag-1 autocorrelation per specification
are in the snapshot; they are in-sample diagnostics, not evidence
of forecast skill. That judgement is B25's.
