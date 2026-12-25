# Forecast benchmarks (B23)

Experimental diagnostics only. No current-origin future values are
published, this is not an official forecast, and it is not the B25
backtest. A published forecast stays no-go until B25/B26.

## Methods (parameters fixed in advance)

Last value; mean; moving average (daily 20 / monthly 6 / quarterly 4
numeric observations); seasonal naive (period 5/12/4, missing lag =
unavailable, never zero); drift; damped drift (phi 0.9); simple
exponential smoothing (alpha 0.05..0.95 chosen by one-step SSE inside
each training window only); AR(1) with intercept by OLS on
consecutive numeric pairs, unavailable when |phi| >= 0.999.
statsmodels is not a dependency; all methods are pure Python and
take only the training window, so future data cannot leak in.

## Preliminary rolling diagnostics

Expanding window, min train daily 250 / monthly 36 / quarterly 12,
origins every 5 daily observations (monthly every period), exact
B22 observation-step horizons, missing targets skipped. Metrics:
MAE, RMSE, MASE (denominator = in-sample seasonal-naive MAE of each
training window), bias (forecast - actual) and directional accuracy.
Rows show their own origin count; the lowest-MAE label is computed
only among full-sample methods for that horizon, so a method that is
unavailable in hard windows cannot win on an easier subset. Lowest
MAE is descriptive, not model selection. Diagnostics are
pseudo-real-time on final revised data (no vintage archive). Only
B22 go/conditional targets are evaluated (16); certified daily L,
provision, policy, valuation/proxy and all quarterly targets are
excluded (16).

## Genuine result, snapshot 2026-12-25

384 diagnostic rows (16 targets x 3 horizons x 8 methods). Daily
origins: UZONIA/spread 186, components/turnover about 84. Monthly
origins: bulletin stocks 38, historical interbank 73, remittances
52. Moving average is lowest-MAE for correspondent balances, reserve
deviation and repo turnover at every horizon; SES/moving average for
UZONIA and spread (7d MAE 0.199 / 0.182 pp). Trending absorption and
implied reserve target are drift-dominated with MASE far above 1 at
90d, i.e. benchmarks are poor there in seasonal-naive units. Monthly
stocks favour drift/damped drift/SES; seasonal naive is generally
poor except remittances at 6m. These are benchmark bars for B24/B25,
not publishable forecasts.

| Target | Origins | Lowest-MAE (full-sample) vs last-value |
|---|---:|---|
| aggregate_liquidity/daily:correspondent (billion UZS) | 84 | 7d: moving_average 1610.5625 (last 2320.416667, MASE 1.101178, n=84); 30d: moving_average 1760.924405 (last 1945.785714, MASE 0.915813, n=84); 90d: moving_average 1871.033929 (last 2035.821429, MASE 0.956776, n=84) |
| derived:implied_reserve_averaging_target (billion UZS) | 84 | 7d: last 112.22619 (last 112.22619, MASE 1.289624, n=84); 30d: drift 378.04042 (last 443.214286, MASE 5.013533, n=84); 90d: drift 474.701417 (last 1068.595238, MASE 11.896763, n=84) |
| aggregate_liquidity/daily:absorption (billion UZS) | 84 | 7d: ses 3214.338889 (last 3215.607143, MASE 1.752715, n=84); 30d: drift 4227.821799 (last 5159.261905, MASE 2.921133, n=84); 90d: drift 11446.214045 (last 14615.285714, MASE 8.181354, n=84) |
| aggregate_liquidity/daily:reserve_deviation (billion UZS) | 84 | 7d: moving_average 1596.358929 (last 2307.928571, MASE 1.091266, n=84); 30d: moving_average 1830.293452 (last 1970.142857, MASE 0.923885, n=84); 90d: moving_average 1999.029167 (last 2168.22619, MASE 1.020858, n=84) |
| uzonia/daily:rate (percent) | 186 | 7d: moving_average 0.198951 (last 0.218104, MASE 0.999616, n=186); 30d: ses 0.281713 (last 0.287631, MASE 1.357712, n=186); 90d: moving_average 0.404884 (last 0.441211, MASE 2.037619, n=186) |
| derived:uzonia_policy_spread (percentage points) | 186 | 7d: moving_average 0.182172 (last 0.214558, MASE 1.147588, n=186); 30d: ses 0.254243 (last 0.268172, MASE 1.482318, n=186); 90d: ses 0.354204 (last 0.38067, MASE 2.047179, n=186) |
| interbank_deposits/daily:overnight (billion UZS) | 84 | 7d: ar1 361.269171 (last 451.975904, MASE 1.006247, n=83); 30d: moving_average 361.805357 (last 498.119048, MASE 1.109513, n=84); 90d: moving_average 360.605422 (last 450.463855, MASE 1.002645, n=83) |
| interbank_repo/daily:overnight (billion UZS) | 83 | 7d: moving_average 673.316084 (last 825.895181, MASE 1.475484, n=83); 30d: moving_average 699.868614 (last 837.344578, MASE 1.49374, n=83); 90d: moving_average 827.541463 (last 1020.046341, MASE 1.851762, n=82) |
| factor:monetary_base_stock (trillion UZS) | 38 | 1m: ses 4.182355 (last 4.445551, MASE 0.432961, n=38); 3m: damped_drift 5.117976 (last 5.490861, MASE 0.537763, n=38); 6m: drift 6.157787 (last 7.565581, MASE 0.749344, n=38) |
| factor:currency_in_circulation_stock (trillion UZS) | 38 | 1m: drift 2.123577 (last 2.231631, MASE 0.293003, n=38); 3m: drift 3.929466 (last 4.275384, MASE 0.564371, n=38); 6m: drift 5.187124 (last 6.465366, MASE 0.854574, n=38) |
| factor:central_government_liabilities_at_cbu (trillion UZS) | 38 | 1m: ses 5.860611 (last 6.044269, MASE 0.397559, n=38); 3m: ses 8.324309 (last 8.330252, MASE 0.548527, n=38); 6m: moving_average 10.009214 (last 10.257562, MASE 0.675016, n=38) |
| factor:required_reserve_balance_stock (trillion UZS) | 38 | 1m: damped_drift 0.386438 (last 0.396336, MASE 0.176301, n=38); 3m: drift 0.62039 (last 0.753249, MASE 0.337606, n=38); 6m: drift 0.988031 (last 1.276841, MASE 0.587505, n=38) |
| historical/monthly:turnover_bn_uzs (billion UZS) | 73 | 1m: ses 3957.167509 (last 4203.750209, MASE 1.394967, n=73); 3m: last 5178.829287 (last 5178.829287, MASE 1.863211, n=73); 6m: ses 6759.406638 (last 6928.841081, MASE 2.814021, n=73) |
| historical/monthly:outstanding_bn_uzs (billion UZS) | 73 | 1m: damped_drift 730.737087 (last 731.508683, MASE 0.617721, n=73); 3m: drift 1282.23008 (last 1295.878884, MASE 1.070349, n=73); 6m: drift 1657.63017 (last 1714.11565, MASE 1.378198, n=73) |
| historical/monthly:weighted_rate_percent (percent) | 73 | 1m: ar1 0.537254 (last 0.554341, MASE 0.248724, n=73); 3m: ar1 0.916678 (last 1.023124, MASE 0.459694, n=73); 6m: mean 0.950715 (last 1.276321, MASE 0.572493, n=73) |
| remittances (USD million) | 52 | 1m: last 175.403846 (last 175.403846, MASE 0.7279, n=52); 3m: last 411.5 (last 411.5, MASE 1.744712, n=52); 6m: seasonal_naive 450.038462 (last 578.788462, MASE 2.44081, n=52) |
