# Forecast feasibility (B22)

No forecast is published. B22 decides, by target and horizon, whether
forecast research is defensible at all. A published forecast stays
no-go for every target until B25 rolling-origin backtesting and B26
interval validation pass.

## Criteria (stated before judging)

- Sample: numeric n >= min_train + horizon steps + preliminary
  origins - 1, with min_train daily 250 / monthly 36 / quarterly 12
  and preliminary origins daily 100 / monthly 24 / quarterly 12.
- Missing share at most 20%; recent coverage at least 80% (daily:
  last 90 calendar days of eligible rows; monthly: last 12 months;
  quarterly: last 4 quarters). Blank is missing, never zero.
- Current-origin age: daily at most 7 calendar days; monthly at most
  4 months (operational bulletin lag, not an official CBU deadline);
  quarterly latest is the last completed quarter. Older targets are
  historical-diagnostic only.
- Daily horizons are calendar 7/30/90 days, mapped explicitly to
  about 5/21/63 publication observations. Monthly 1/3/6, quarterly
  1/2/4.
- Seasonal benchmarks need at least two full cycles (daily
  5-observation week, monthly 12, quarterly 4).
- After a definition-changing break (UZONIA methodology 2022, REPO
  base 2025-08-01) the post-break segment must reach min_train.
  Recent regime/instrument breaks make long horizons conditional.
- Policy decisions, scheduled reserve parameters, valuation stocks
  (gold, NFA) and the labelled other-liabilities proxy are not
  primary liquidity forecast targets.
- No real-time vintage archive is stored. Evaluation is
  pseudo-real-time on final revised data, labelled as such; revised
  data must never be presented as known at the origin.

## Diagnostics

Per target the snapshot stores coverage/missing/recent coverage/age,
distribution, lag-1 autocorrelation of levels and changes, ADF
stationarity (constant, BIC lag, asymptotic MacKinnon critical
values; pure Python because statsmodels is not a dependency; only on
gap-free equally spaced sequences), day-of-week/month-of-year
eta-squared, month-end and quarter-end descriptive effects,
structural-break segments from the B13 registry, publication/vintage
and leakage risks. Exact reserve-maintenance and fiscal payment
calendars, the future policy-meeting calendar and a validated FX /
signed-intervention series are not in the snapshot and are recorded
unavailable, not proxied silently; calendar month-end is a labelled
proxy only.

## Genuine result, snapshot 2026-12-25 (release lw-2c94f07638f0c028d0b4)

32 targets, 96 target-horizon decisions: 6 go-research,
42 conditional-research, 42 no-go (incl. 9 not-primary),
6 not-a-forecast-target. Only correspondent balances, UZONIA and the
UZONIA-policy spread are go-research at 7/30 days; all three are
conditional at 90 days. Certified daily structural liquidity is
no-go at every horizon (352/740 numeric, 52.4% missing, 9.5% recent
coverage): blank provision is not zero and current coverage has
collapsed. Every quarterly target is no-go at seven quarters (four
for securities net impact). Monthly bulletin stocks end 2026-07
(historical interbank 2026-06) against a 2026-12-25 origin, so they
are conditional historical diagnostics, not current-origin inputs.
Remittances (to 2026-09) are conditional on the pinned snapshot.

| Target | Freq | Numeric/eligible | Missing | Recent | Last numeric | ADF | Decisions |
|---|---|---:|---:|---:|---|---:|---|
| derived:structural_liquidity | daily | 352/740 | 52.4% | 9.5% | 2026-12-21 | — | no_go/no_go/no_go |
| aggregate_liquidity/daily:correspondent | daily | 731/731 | 0.0% | 100.0% | 2026-12-24 | -1.5539 | go_research/go_research/conditional_research |
| derived:implied_reserve_averaging_target | daily | 731/731 | 0.0% | 100.0% | 2026-12-24 | 0.9616 | conditional_research/conditional_research/conditional_research |
| aggregate_liquidity/daily:absorption | daily | 731/731 | 0.0% | 100.0% | 2026-12-24 | 0.9873 | conditional_research/conditional_research/conditional_research |
| aggregate_liquidity/daily:provision | daily | 352/731 | 51.8% | 9.5% | 2026-12-21 | — | no_go/no_go/no_go |
| aggregate_liquidity/daily:reserve_deviation | daily | 731/731 | 0.0% | 100.0% | 2026-12-24 | -7.5424 | conditional_research/conditional_research/conditional_research |
| uzonia/daily:rate | daily | 1240/1240 | 0.0% | 100.0% | 2026-12-24 | -3.5901 | go_research/go_research/conditional_research |
| derived:uzonia_policy_spread | daily | 1240/1240 | 0.0% | 100.0% | 2026-12-24 | -5.0559 | go_research/go_research/conditional_research |
| interbank_deposits/daily:overnight | daily | 719/738 | 2.6% | 96.8% | 2026-12-24 | — | conditional_research/conditional_research/conditional_research |
| interbank_repo/daily:overnight | daily | 724/734 | 1.4% | 98.4% | 2026-12-24 | — | conditional_research/conditional_research/conditional_research |
| policy | daily | 2551/2551 | 0.0% | 100.0% | 2026-12-25 | -2.9216 | not_a_forecast_target/not_a_forecast_target/not_a_forecast_target |
| factor:monetary_base_stock | monthly | 79/79 | 0.0% | 100.0% | 2026-07 | 1.4336 | conditional_research/conditional_research/conditional_research |
| factor:currency_in_circulation_stock | monthly | 79/79 | 0.0% | 100.0% | 2026-07 | 1.6704 | conditional_research/conditional_research/conditional_research |
| factor:central_government_liabilities_at_cbu | monthly | 79/79 | 0.0% | 100.0% | 2026-07 | -1.6021 | conditional_research/conditional_research/conditional_research |
| factor:required_reserve_balance_stock | monthly | 79/79 | 0.0% | 100.0% | 2026-07 | 0.1285 | conditional_research/conditional_research/conditional_research |
| factor:monetary_gold_valuation_stock | monthly | 79/79 | 0.0% | 100.0% | 2026-07 | 3.9543 | no_go_primary_target/no_go_primary_target/no_go_primary_target |
| factor:net_foreign_assets_valuation_stock | monthly | 79/79 | 0.0% | 100.0% | 2026-07 | 2.126 | no_go_primary_target/no_go_primary_target/no_go_primary_target |
| factor:other_liabilities_to_banks_proxy | monthly | 79/79 | 0.0% | 100.0% | 2026-07 | 1.8197 | no_go_primary_target/no_go_primary_target/no_go_primary_target |
| historical/monthly:turnover_bn_uzs | monthly | 114/114 | 0.0% | 100.0% | 2026-06 | -0.9642 | conditional_research/conditional_research/conditional_research |
| historical/monthly:outstanding_bn_uzs | monthly | 114/114 | 0.0% | 100.0% | 2026-06 | -0.1452 | conditional_research/conditional_research/conditional_research |
| historical/monthly:weighted_rate_percent | monthly | 114/114 | 0.0% | 100.0% | 2026-06 | -4.1682 | conditional_research/conditional_research/conditional_research |
| remittances | monthly | 93/93 | 0.0% | 100.0% | 2026-09 | -0.9322 | conditional_research/conditional_research/conditional_research |
| derived:policy_monthly_mean | monthly | 377/390 | 3.3% | 100.0% | 2026-11 | — | not_a_forecast_target/not_a_forecast_target/not_a_forecast_target |
| review:structural_liquidity:quarterly_average_stock | quarterly | 7/7 | 0.0% | 100.0% | 2026-Q3 | — | no_go/no_go/no_go |
| review:budget_operations_liquidity_contribution:cumulative_quarterly_flow | quarterly | 7/7 | 0.0% | 100.0% | 2026-Q3 | — | no_go/no_go/no_go |
| review:cash_circulation_liquidity_contribution:cumulative_quarterly_flow | quarterly | 7/7 | 0.0% | 100.0% | 2026-Q3 | — | no_go/no_go/no_go |
| review:government_securities_net_liquidity_impact:cumulative_quarterly_flow | quarterly | 4/4 | 0.0% | 100.0% | 2026-Q1 | — | no_go/no_go/no_go |
| review:government_securities_issuance:cumulative_quarterly_flow | quarterly | 7/7 | 0.0% | 100.0% | 2026-Q3 | — | no_go/no_go/no_go |
| review:net_monetary_policy_position:quarterly_average_stock | quarterly | 7/7 | 0.0% | 100.0% | 2026-Q3 | — | no_go/no_go/no_go |
| review:reserve_averaging_requirement:quarterly_average_stock | quarterly | 7/7 | 0.0% | 100.0% | 2026-Q3 | — | no_go/no_go/no_go |
| review:interbank_turnover_total:cumulative_quarterly_flow | quarterly | 7/7 | 0.0% | 100.0% | 2026-Q3 | — | no_go/no_go/no_go |
| borrow_top3 | quarterly | 7/7 | 0.0% | 100.0% | 2026-Q3 | — | no_go/no_go/no_go |

ADF reading (levels, 5% critical value approx -2.86): reserve
deviation (-7.54), spread (-5.06), monthly weighted rate (-4.17) and
UZONIA (-3.59) reject a unit root; correspondent balances (-1.55),
absorption (0.99), implied reserve target (0.96) and monthly stocks
do not. Non-rejection does not prove a unit root and rejection does
not prove forecastability; trending liquidity stocks need
differencing/cointegration care in B24, not level extrapolation.
