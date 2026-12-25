"""Forecast feasibility audit (B22).

This module decides, target by target and horizon by horizon, whether
the validated snapshot can support forecast research at all.  It does
not publish a forecast.  Criteria are stated in ``CRITERIA`` before any
target is judged, and every decision is recomputed from the snapshot
by validation.

Key Uzbekistan-specific constraints encoded here:

* certified daily structural liquidity L is sparse because a blank
  provision cell is missing, never zero (352 of 740 attempted days in
  the 2026-12-25 snapshot, with coverage collapsing in 2026);
* quarterly review targets have only seven quarters, far below any
  defensible training/evaluation sample;
* monthly bulletin stocks lag the daily origin by months, so they can
  support historical benchmark diagnostics but not a current-origin
  forecast;
* the policy rate is a decision variable, reserve parameters are
  scheduled policy settings, gold/NFA are valuation stocks and the
  other-liabilities series is a labelled proxy -- none is a primary
  liquidity forecast target;
* no real-time vintage archive is stored in the snapshot, so any
  rolling evaluation before B25 is pseudo-real-time on final revised
  data and must be labelled as such.

Stationarity is assessed with an augmented Dickey-Fuller regression
(constant, lag length by BIC) implemented in pure Python because
statsmodels is not a project dependency.  Critical values are the
usual asymptotic MacKinnon values for the constant-only case and are
labelled approximate.  The test is only run on an equally spaced
numeric sequence with no missing eligible periods; otherwise it is
reported unavailable rather than computed on a silently compressed
sample.
"""
import math
from collections import Counter
from datetime import date, timedelta

from liquiditywatch.comparisons import catalogue, extract

SCHEMA = 1
CLASSIFICATION = "forecast_feasibility_audit_no_forecast_published"
DISCLAIMER = (
    "Feasibility audit only: no forecast is published. Decisions are "
    "go/conditional/no-go for forecast research by target and horizon "
    "under criteria stated before judging. Rolling diagnostics use "
    "final revised data because no real-time vintage archive is "
    "stored; they are pseudo-real-time, not real-time. Blank cells "
    "stay missing, never zero.")

# Criteria are fixed here, before results, and copied into the payload
# so a reader can see the bar each target was judged against.
CRITERIA = {
    "published_forecast": (
        "no-go for every target until rolling-origin backtesting "
        "(B25) and interval validation (B26) pass; B22/B23 publish "
        "no future values"),
    "min_train": {"daily": 250, "monthly": 36, "quarterly": 12},
    "min_preliminary_origins": {"daily": 100, "monthly": 24,
                                "quarterly": 12},
    "sample_rule": ("numeric n >= min_train + horizon_steps + "
                    "min_preliminary_origins - 1"),
    "missing_share_max": 0.20,
    "recent_coverage_min": 0.80,
    "recent_window": {"daily": "last 90 calendar days of eligible rows",
                      "monthly": "last 12 eligible months",
                      "quarterly": "last 4 eligible quarters"},
    "current_origin_max_age": {
        "daily": "7 calendar days",
        "monthly": "4 months (operational bulletin lag, not an "
                   "official CBU deadline)",
        "quarterly": "latest is the last completed quarter"},
    "seasonal_benchmark": ("at least two full seasonal cycles "
                           "(daily 5-observation week, monthly 12, "
                           "quarterly 4)"),
    "definition_break": ("after a definition-changing break the "
                         "post-break numeric segment must reach "
                         "min_train, otherwise conditional"),
    "excluded_primary_targets": (
        "policy decision variables, scheduled reserve parameters, "
        "valuation stocks and labelled proxies are not primary "
        "liquidity forecast targets"),
    "vintages": ("no real-time vintage archive in snapshot; "
                 "evaluation is pseudo-real-time on final data"),
}
HORIZONS = {
    # Daily horizons are calendar days; steps are the approximate
    # number of publication/business observations they span.  The
    # mapping is stated, not hidden: 7d~5, 30d~21, 90d~63.
    "daily": [{"label": "7d", "calendar_days": 7, "steps": 5},
              {"label": "30d", "calendar_days": 30, "steps": 21},
              {"label": "90d", "calendar_days": 90, "steps": 63}],
    "monthly": [{"label": "1m", "steps": 1},
                {"label": "3m", "steps": 3},
                {"label": "6m", "steps": 6}],
    "quarterly": [{"label": "1q", "steps": 1},
                  {"label": "2q", "steps": 2},
                  {"label": "4q", "steps": 4}],
}
SEASONAL_PERIOD = {"daily": 5, "monthly": 12, "quarterly": 4}
# Breaks that change what the number means, not merely the regime.
DEFINITION_BREAKS = {"uzonia_methodology_2022", "uzonia_repo_base_2025"}
# Instrument changes alter composition/regime; conditional, not a
# redefinition of the outstanding stock.
REGIME_BREAKS = {"absorption_cbu_bonds_2025", "absorption_repo_2026",
                 "reserve_reform_2024", "reserve_base_reform_start_2025",
                 "reserve_base_scope_2025q4", "reserve_ratio_2026_01",
                 "reserve_ratio_2026_07"}

# Candidate targets: (comparison-catalogue id, role, target-specific
# caveats).  Roles: primary, component, market, macro_context,
# decision_variable, valuation, proxy.
TARGETS = (
    ("derived:structural_liquidity", "primary",
     ("blank_provision_missing_never_zero", "coverage_collapse_2026")),
    ("aggregate_liquidity/daily:correspondent", "component", ()),
    ("derived:implied_reserve_averaging_target", "component",
     ("reserve_base_schedule_unpublished",)),
    ("aggregate_liquidity/daily:absorption", "component",
     ("absorption_instrument_changed_2025_2026",)),
    ("aggregate_liquidity/daily:provision", "component",
     ("blank_semantics_unresolved",)),
    ("aggregate_liquidity/daily:reserve_deviation", "component",
     ("reserve_base_schedule_unpublished",)),
    ("uzonia/daily:rate", "market",
     ("repo_base_since_2025_08_01", "future_policy_decisions_unknown")),
    ("derived:uzonia_policy_spread", "market",
     ("future_policy_decisions_unknown",)),
    ("interbank_deposits/daily:overnight", "market",
     ("turnover_blank_semantics_unresolved", "turnover_not_stock")),
    ("interbank_repo/daily:overnight", "market",
     ("turnover_blank_semantics_unresolved", "turnover_not_stock")),
    ("policy", "decision_variable",
     ("policy_decision_not_forecast_target",)),
    ("factor:monetary_base_stock", "macro_context",
     ("monthly_bulletin_lag",)),
    ("factor:currency_in_circulation_stock", "macro_context",
     ("monthly_bulletin_lag", "fiscal_calendar_cash_demand")),
    ("factor:central_government_liabilities_at_cbu", "macro_context",
     ("monthly_bulletin_lag", "fiscal_operations")),
    ("factor:required_reserve_balance_stock", "macro_context",
     ("monthly_bulletin_lag", "reserve_base_schedule_unpublished")),
    ("factor:monetary_gold_valuation_stock", "valuation",
     ("valuation_not_flow", "gold_price_fx_confounded")),
    ("factor:net_foreign_assets_valuation_stock", "valuation",
     ("valuation_not_flow", "fx_valuation_confounded")),
    ("factor:other_liabilities_to_banks_proxy", "proxy",
     ("labelled_proxy_not_autonomous",)),
    ("historical/monthly:turnover_bn_uzs", "market",
     ("monthly_bulletin_lag", "turnover_not_stock")),
    ("historical/monthly:outstanding_bn_uzs", "market",
     ("monthly_bulletin_lag",)),
    ("historical/monthly:weighted_rate_percent", "market",
     ("monthly_bulletin_lag",)),
    ("remittances", "macro_context",
     ("pinned_snapshot_no_auto_sync", "fx_channel")),
    ("derived:policy_monthly_mean", "decision_variable",
     ("policy_decision_not_forecast_target",)),
    ("review:structural_liquidity:quarterly_average_stock", "primary",
     ("seven_quarters_only", "review_publication_lag")),
    ("review:budget_operations_liquidity_contribution:"
     "cumulative_quarterly_flow", "macro_context",
     ("seven_quarters_only", "fiscal_calendar")),
    ("review:cash_circulation_liquidity_contribution:"
     "cumulative_quarterly_flow", "macro_context",
     ("seven_quarters_only",)),
    ("review:government_securities_net_liquidity_impact:"
     "cumulative_quarterly_flow", "macro_context",
     ("sparse_narrative_field",)),
    ("review:government_securities_issuance:cumulative_quarterly_flow",
     "macro_context", ("seven_quarters_only", "gross_flow_not_net")),
    ("review:net_monetary_policy_position:quarterly_average_stock",
     "component", ("seven_quarters_only",)),
    ("review:reserve_averaging_requirement:quarterly_average_stock",
     "component", ("seven_quarters_only",
                   "reserve_base_schedule_unpublished")),
    ("review:interbank_turnover_total:cumulative_quarterly_flow",
     "market", ("seven_quarters_only", "turnover_not_stock")),
    ("borrow_top3", "market", ("seven_quarters_only",)),
)


def _round(value, digits=6):
    return round(value, digits) if isinstance(value, float) \
        and math.isfinite(value) else value


def _mean(values):
    return sum(values) / len(values) if values else None


def _sd(values):
    if len(values) < 2:
        return None
    mean = _mean(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values)
                     / (len(values) - 1))


def _autocorr(values, lag=1):
    if len(values) <= lag + 2:
        return None
    mean = _mean(values)
    denom = sum((v - mean) ** 2 for v in values)
    if denom <= 0:
        return None
    return sum((values[i] - mean) * (values[i - lag] - mean)
               for i in range(lag, len(values))) / denom


def _solve(matrix, vector):
    """Gaussian elimination with partial pivoting (small systems)."""
    n = len(vector)
    rows = [list(matrix[i]) + [vector[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < 1e-12:
            return None
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(col + 1, n):
            factor = rows[r][col] / rows[col][col]
            for c in range(col, n + 1):
                rows[r][c] -= factor * rows[col][c]
    out = [0.0] * n
    for i in range(n - 1, -1, -1):
        out[i] = (rows[i][n] - sum(rows[i][j] * out[j]
                                   for j in range(i + 1, n))) \
            / rows[i][i]
    return out


def _ols(x_rows, y):
    k = len(x_rows[0])
    xtx = [[sum(row[i] * row[j] for row in x_rows)
            for j in range(k)] for i in range(k)]
    xty = [sum(row[i] * y[t] for t, row in enumerate(x_rows))
           for i in range(k)]
    beta = _solve(xtx, xty)
    if beta is None:
        return None
    residuals = [y[t] - sum(beta[j] * x_rows[t][j] for j in range(k))
                 for t in range(len(y))]
    rss = sum(r * r for r in residuals)
    inverse_columns = []
    for j in range(k):
        unit = [1.0 if i == j else 0.0 for i in range(k)]
        column = _solve(xtx, unit)
        if column is None:
            return None
        inverse_columns.append(column)
    dof = len(y) - k
    if dof <= 0:
        return None
    sigma2 = rss / dof
    se = [math.sqrt(max(sigma2 * inverse_columns[j][j], 0.0))
          for j in range(k)]
    return {"beta": beta, "se": se, "rss": rss, "n": len(y), "k": k}


def adf_test(values):
    """Augmented Dickey-Fuller (constant, BIC lag choice).

    Returns None when the sample is too short or degenerate.  The
    caller must only pass an equally spaced, gap-free sequence.
    Critical values are asymptotic MacKinnon constant-only values,
    labelled approximate in the payload.
    """
    n = len(values)
    if n < 40 or _sd(values) in (None, 0.0):
        return None
    max_lag = min(12, int(12 * (n / 100) ** 0.25))
    best = None
    for lag in range(max_lag + 1):
        rows, y = [], []
        for t in range(lag + 1, n):
            row = [1.0, values[t - 1]]
            row += [values[t - j] - values[t - j - 1]
                    for j in range(1, lag + 1)]
            rows.append(row)
            y.append(values[t] - values[t - 1])
        fit = _ols(rows, y)
        if fit is None or fit["se"][1] <= 0:
            continue
        bic = fit["n"] * math.log(max(fit["rss"], 1e-300) / fit["n"]) \
            + fit["k"] * math.log(fit["n"])
        if best is None or bic < best["bic"]:
            best = {**fit, "lag": lag, "bic": bic}
    if best is None:
        return None
    statistic = best["beta"][1] / best["se"][1]
    return {
        "statistic": _round(statistic, 4),
        "lag": best["lag"],
        "n_regression": best["n"],
        "critical_values_approx": {"1%": -3.43, "5%": -2.86,
                                   "10%": -2.57},
        "reject_unit_root_5pct": statistic < -2.86,
        "specification": "constant, no trend; lag by BIC; "
                         "asymptotic critical values",
    }


def _eta_squared(groups):
    """Share of variance between group means (seasonality strength)."""
    values = [v for group in groups.values() for v in group]
    if len(values) < 20 or len(groups) < 2:
        return None
    mean = _mean(values)
    total = sum((v - mean) ** 2 for v in values)
    if total <= 0:
        return None
    between = sum(len(group) * (_mean(group) - mean) ** 2
                  for group in groups.values() if group)
    return between / total


def _month_grid(first, last):
    out, year, month = [], int(first[:4]), int(first[5:7])
    while f"{year:04d}-{month:02d}" <= last:
        out.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return out


def _quarter_grid(first, last):
    out = []
    year, quarter = int(first[:4]), int(first[-1])
    while f"{year}-Q{quarter}" <= last:
        out.append(f"{year}-Q{quarter}")
        quarter += 1
        if quarter == 5:
            year, quarter = year + 1, 1
    return out


def grid_series(data, research, entry):
    """Eligible-period grid with None for missing, never zero.

    Daily grids are the published rows (publication days); monthly
    and quarterly grids are complete calendar grids between the
    first and last numeric period so gaps are visible.
    """
    numeric = extract(data, research, entry)
    if not numeric:
        return []
    frequency = entry["frequency"]
    kind = entry["extraction"]["kind"]
    if frequency == "daily":
        if kind == "series":
            periods = [p for p, _ in data["series"]
                       [entry["extraction"]["key"]]["points"]]
        elif kind == "structural":
            periods = [p for p, *_ in
                       data["structural_liquidity"]["points"]]
        elif kind == "policy_daily":
            # Decision variable: audit only the modern framework era.
            periods = sorted(p for p in numeric if p >= "2020-01-01")
            numeric = {p: numeric[p] for p in periods}
        else:
            periods = sorted(numeric)
        return [(p, numeric.get(p)) for p in periods]
    if frequency == "monthly":
        periods = _month_grid(min(numeric), max(numeric))
        return [(p, numeric.get(p)) for p in periods]
    periods = _quarter_grid(min(numeric), max(numeric))
    return [(p, numeric.get(p)) for p in periods]


def _period_date(period, frequency):
    if frequency == "daily":
        return date.fromisoformat(period)
    if frequency == "monthly":
        return date(int(period[:4]), int(period[5:7]), 1)
    return date(int(period[:4]), (int(period[-1]) - 1) * 3 + 1, 1)


def _age(period, frequency, asof):
    if period is None:
        return None
    start = _period_date(period, frequency)
    if frequency == "daily":
        return {"value": (asof - start).days, "unit": "calendar_days"}
    months = (asof.year - start.year) * 12 + asof.month - start.month
    if frequency == "monthly":
        return {"value": months, "unit": "months"}
    return {"value": months // 3, "unit": "quarters_since_start"}


def _calendar_effects(grid, frequency):
    numeric = [(p, v) for p, v in grid if v is not None]
    values = [v for _, v in numeric]
    effects = {}
    if frequency == "daily" and len(values) >= 60:
        by_dow = {}
        for period, value in numeric:
            by_dow.setdefault(
                date.fromisoformat(period).weekday(), []).append(value)
        effects["day_of_week_eta_squared"] = _round(
            _eta_squared(by_dow), 4)
        effects["day_of_week_means"] = {
            str(day): _round(_mean(group), 4)
            for day, group in sorted(by_dow.items())}
        month_end = [v for p, v in numeric
                     if (date.fromisoformat(p) + timedelta(days=3)).month
                     != date.fromisoformat(p).month]
        rest = [v for p, v in numeric
                if (date.fromisoformat(p) + timedelta(days=3)).month
                == date.fromisoformat(p).month]
        quarter_end = [v for p, v in numeric
                       if date.fromisoformat(p).month in (3, 6, 9, 12)
                       and (date.fromisoformat(p)
                            + timedelta(days=5)).month
                       != date.fromisoformat(p).month]
        sd = _sd(values)
        effects["month_end_last3d_mean_minus_rest"] = _round(
            _mean(month_end) - _mean(rest), 4) \
            if month_end and rest else None
        effects["month_end_standardised"] = _round(
            (_mean(month_end) - _mean(rest)) / sd, 4) \
            if month_end and rest and sd else None
        effects["quarter_end_last5d_n"] = len(quarter_end)
        effects["quarter_end_mean_minus_overall"] = _round(
            _mean(quarter_end) - _mean(values), 4) \
            if quarter_end else None
    elif frequency == "monthly" and len(values) >= 36:
        by_month = {}
        for period, value in numeric:
            by_month.setdefault(int(period[5:7]), []).append(value)
        effects["month_of_year_eta_squared"] = _round(
            _eta_squared(by_month), 4)
        effects["december_mean_minus_rest"] = _round(
            _mean(by_month.get(12, []))
            - _mean([v for p, v in numeric if p[5:7] != "12"]), 4) \
            if by_month.get(12) else None
        effects["quarter_end_month_mean_minus_rest"] = _round(
            _mean([v for p, v in numeric
                   if int(p[5:7]) in (3, 6, 9, 12)])
            - _mean([v for p, v in numeric
                     if int(p[5:7]) not in (3, 6, 9, 12)]), 4)
    elif frequency == "quarterly":
        effects["seasonality"] = (
            "unavailable: fewer than two full annual cycles")
    effects["reserve_averaging_period"] = (
        "exact maintenance-period calendar not in snapshot; "
        "calendar month-end is a proxy only")
    effects["fiscal_calendar"] = (
        "tax/budget payment dates not in snapshot; month/quarter-end "
        "effects are descriptive proxies")
    effects["policy_meetings"] = (
        "future meeting calendar not in snapshot; policy changes are "
        "known only ex post from intervals")
    effects["fx"] = ("no validated FX-rate or signed-intervention "
                     "series in snapshot")
    return effects


def _break_diagnostics(data, target_id, grid, frequency):
    records = (data.get("structural_breaks") or {}).get("breaks", [])
    relevant = [r for r in records
                if target_id in r.get("affected_indicators", [])]
    numeric = [(p, v) for p, v in grid if v is not None]
    rows = []
    for record in relevant:
        effective = record.get("effective_date")
        post = []
        if effective and len(effective) == 10 and numeric:
            start = date.fromisoformat(effective)
            post = [(p, v) for p, v in numeric
                    if _period_date(p, frequency) >= start]
        rows.append({
            "id": record["id"], "status": record["status"],
            "effective_date": effective,
            "precision": record.get("date_precision"),
            "model_use": record.get("model_use"),
            "definition_changing": record["id"] in DEFINITION_BREAKS,
            "regime_break": record["id"] in REGIME_BREAKS,
            "post_break_numeric": len(post) if effective
            and len(effective) == 10 else None,
        })
    return rows


def audit_target(data, research, entry, role, caveats, asof):
    frequency = entry["frequency"]
    grid = grid_series(data, research, entry)
    numeric = [(p, v) for p, v in grid if v is not None]
    values = [v for _, v in numeric]
    eligible = len(grid)
    missing = eligible - len(numeric)
    longest_gap = gap = 0
    for _, value in grid:
        gap = gap + 1 if value is None else 0
        longest_gap = max(longest_gap, gap)
    # Recent coverage window.
    if frequency == "daily" and grid:
        horizon = _period_date(grid[-1][0], frequency)
        recent = [(p, v) for p, v in grid
                  if (horizon - _period_date(p, frequency)).days < 90]
    elif frequency == "monthly":
        recent = grid[-12:]
    else:
        recent = grid[-4:]
    recent_numeric = sum(1 for _, v in recent if v is not None)
    recent_coverage = recent_numeric / len(recent) if recent else None
    last_period = numeric[-1][0] if numeric else None
    age = _age(last_period, frequency, asof)
    # Stationarity only on a gap-free equally spaced sequence.
    gap_free = eligible == len(numeric) and eligible > 0
    adf = adf_test(values) if gap_free else None
    differences = [values[i] - values[i - 1]
                   for i in range(1, len(values))]
    breaks = _break_diagnostics(data, entry["id"], grid, frequency)
    definition_post = [r["post_break_numeric"] for r in breaks
                       if r["definition_changing"]
                       and r["status"] == "realised"
                       and r["post_break_numeric"] is not None]
    regime_recent = any(
        r["regime_break"] and r["status"] == "realised"
        and r["post_break_numeric"] is not None
        and r["post_break_numeric"] < CRITERIA["min_train"][frequency]
        for r in breaks)
    seasonal_cycles = len(numeric) / SEASONAL_PERIOD[frequency]
    current_age_ok = True
    if age is None:
        current_age_ok = False
    elif frequency == "daily":
        current_age_ok = age["value"] <= 7
    elif frequency == "monthly":
        current_age_ok = age["value"] <= 4
    else:
        # Latest quarter is the last completed quarter (or current).
        current_age_ok = age["value"] <= 1
    decisions = {}
    for horizon in HORIZONS[frequency]:
        reasons = []
        required = CRITERIA["min_train"][frequency] + horizon["steps"] \
            + CRITERIA["min_preliminary_origins"][frequency] - 1
        sample_ok = len(numeric) >= required
        if not sample_ok:
            reasons.append(
                f"sample {len(numeric)} < required {required} "
                f"(train {CRITERIA['min_train'][frequency]} + horizon "
                f"{horizon['steps']} + origins "
                f"{CRITERIA['min_preliminary_origins'][frequency]} - 1)")
        missing_share = missing / eligible if eligible else 1.0
        if missing_share > CRITERIA["missing_share_max"]:
            reasons.append(
                f"missing share {missing_share:.1%} > "
                f"{CRITERIA['missing_share_max']:.0%}")
        if recent_coverage is None or \
                recent_coverage < CRITERIA["recent_coverage_min"]:
            reasons.append(
                f"recent coverage {recent_coverage} < "
                f"{CRITERIA['recent_coverage_min']:.0%}")
        conditional = []
        if not current_age_ok:
            conditional.append(
                "stale for a current-origin forecast "
                f"(age {age['value']} {age['unit']}); historical "
                "diagnostics only")
        if definition_post and min(definition_post) < \
                CRITERIA["min_train"][frequency]:
            conditional.append(
                "post-definition-break segment "
                f"{min(definition_post)} < min_train")
        long_horizon = horizon["steps"] >= (
            63 if frequency == "daily" else
            6 if frequency == "monthly" else 4)
        if regime_recent and long_horizon:
            conditional.append(
                "recent regime/instrument break inside min_train "
                "window (long horizon)")
        always_conditional = {
            "blank_semantics_unresolved",
            "blank_provision_missing_never_zero",
            "reserve_base_schedule_unpublished",
            "absorption_instrument_changed_2025_2026",
            "turnover_blank_semantics_unresolved",
            "pinned_snapshot_no_auto_sync",
        }
        flagged = [c for c in caveats if c in always_conditional
                   or (long_horizon and c in (
                       "future_policy_decisions_unknown",
                       "fiscal_operations", "fiscal_calendar"))]
        if flagged:
            conditional.append("caveats: " + ", ".join(flagged))
        if role == "decision_variable":
            decision = "not_a_forecast_target"
        elif role in ("valuation", "proxy"):
            decision = "no_go_primary_target"
            reasons.append(
                f"{role} series excluded as a primary liquidity "
                "forecast target")
        elif reasons:
            decision = "no_go"
        elif conditional:
            decision = "conditional_research"
        else:
            decision = "go_research"
        decisions[horizon["label"]] = {
            "decision": decision,
            "required_numeric": required,
            "sample_ok": sample_ok,
            "reasons": reasons,
            "conditional_reasons": conditional,
            "published_forecast": "no_go_until_b25_b26",
        }
    return {
        "id": entry["id"], "names": entry["names"], "role": role,
        "frequency": frequency, "unit": entry["unit"],
        "measure_type": entry["measure_type"],
        "measure_class": entry["measure_class"],
        "caveats": list(caveats),
        "coverage": {
            "first": grid[0][0] if grid else None,
            "last_eligible": grid[-1][0] if grid else None,
            "last_numeric": last_period,
            "eligible": eligible, "numeric": len(numeric),
            "missing": missing,
            "missing_share": _round(missing / eligible, 6)
            if eligible else None,
            "longest_missing_run_periods": longest_gap,
            "recent_eligible": len(recent),
            "recent_numeric": recent_numeric,
            "recent_coverage": _round(recent_coverage, 6),
            "age_at_asof": age,
            "current_origin_age_ok": current_age_ok,
        },
        "distribution": {
            "mean": _round(_mean(values), 6),
            "sd": _round(_sd(values), 6),
            "min": _round(min(values), 6) if values else None,
            "max": _round(max(values), 6) if values else None,
            "last_value": _round(values[-1], 6) if values else None,
            "lag1_autocorr_levels": _round(_autocorr(values), 4),
            "lag1_autocorr_changes": _round(_autocorr(differences), 4),
            "change_sd": _round(_sd(differences), 6),
        },
        "stationarity": {
            "adf": adf,
            "adf_status": "computed_gap_free" if adf else
            ("unavailable_missing_periods" if not gap_free
             else "unavailable_short_or_degenerate"),
            "note": ("ADF on levels; non-rejection does not prove a "
                     "unit root, rejection does not prove forecastability"),
        },
        "seasonality": {
            "seasonal_period_observations": SEASONAL_PERIOD[frequency],
            "cycles": _round(seasonal_cycles, 3),
            "seasonal_benchmark_eligible": seasonal_cycles >= 2,
            "calendar_effects": _calendar_effects(grid, frequency),
        },
        "structural_breaks": breaks,
        "publication": {
            "source": entry.get("source"),
            "real_time_vintages_available": False,
            "revision_basis": ("final revised snapshot; bounded "
                               "revision log only, no observation "
                               "vintages"),
            "leakage_risks": [
                "revised_data_as_if_known_at_origin",
                "same_period_components_published_together",
                "quarterly_review_published_after_quarter_end"
                if frequency == "quarterly" else
                "publication_lag_must_shift_origin",
            ],
        },
        "decisions": decisions,
    }


def build_feasibility(data, research=None, asof=None):
    if asof is None:
        generated = (data.get("release") or {}).get("generated_at")
        asof = date.fromisoformat(generated[:10]) if generated \
            else date.today()
    entries = {e["id"]: e for e in catalogue(data, research)}
    targets, unavailable = [], []
    for target_id, role, caveats in TARGETS:
        entry = entries.get(target_id)
        if entry is None:
            unavailable.append({"id": target_id, "role": role,
                                "status": "unavailable_not_in_snapshot"})
            continue
        targets.append(audit_target(
            data, research, entry, role, caveats, asof))
    counts = Counter()
    for target in targets:
        for decision in target["decisions"].values():
            counts[decision["decision"]] += 1
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:forecast_feasibility",
        "classification": CLASSIFICATION,
        "disclaimer": DISCLAIMER,
        "asof": asof.isoformat(),
        "criteria": CRITERIA,
        "horizons": HORIZONS,
        "targets": targets,
        "unavailable_targets": unavailable,
        "published_forecast": "unavailable_no_go_until_b25_b26",
        "statsmodels_available": False,
        "dependency_note": ("statsmodels is not a project dependency; "
                            "ADF/benchmarks are pure Python, no new "
                            "dependency added"),
    }
    result["summary"] = {
        "targets": len(targets),
        "unavailable_targets": len(unavailable),
        "decisions_by_horizon": dict(sorted(counts.items())),
        "go_research": counts.get("go_research", 0),
        "conditional_research": counts.get("conditional_research", 0),
        "no_go": counts.get("no_go", 0)
        + counts.get("no_go_primary_target", 0),
        "not_a_forecast_target": counts.get(
            "not_a_forecast_target", 0),
        "published_forecast": result["published_forecast"],
        "asof": result["asof"],
    }
    return result


def summary(feasibility):
    return feasibility["summary"]


def validate_feasibility(feasibility, data, research=None,
                         previous=None):
    if feasibility.get("schema") != SCHEMA:
        raise ValueError("Forecast feasibility schema mismatch")
    if feasibility.get("classification") != CLASSIFICATION:
        raise ValueError("Feasibility must publish no forecast")
    if "no forecast is published" not in \
            feasibility.get("disclaimer", ""):
        raise ValueError("Feasibility disclaimer missing")
    asof = date.fromisoformat(feasibility["asof"])
    rebuilt = build_feasibility(data, research, asof=asof)
    if feasibility != rebuilt:
        raise ValueError("Feasibility does not recompute from snapshot")
    for target in feasibility["targets"]:
        for label, decision in target["decisions"].items():
            if decision["published_forecast"] != \
                    "no_go_until_b25_b26":
                raise ValueError(
                    f"Published forecast not gated: {target['id']} "
                    f"{label}")
            if decision["decision"] == "go_research" and (
                    decision["reasons"]
                    or decision["conditional_reasons"]):
                raise ValueError(
                    f"Go decision with reasons: {target['id']}")
    if previous:
        old_ids = {t["id"] for t in previous.get("targets", [])}
        new_ids = {t["id"] for t in feasibility["targets"]}
        if not old_ids <= new_ids:
            raise ValueError("Feasibility target coverage regressed")
    return True
