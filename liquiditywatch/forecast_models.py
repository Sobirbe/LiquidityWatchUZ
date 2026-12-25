"""Advanced forecast models (B24): specification and estimation.

Evaluates ARIMA/SARIMA, dynamic regression/ARDL, VAR/BVAR-style
shrinkage, state-space (Kalman local linear trend) and damped-trend
ETS for the B22 go/conditional targets only.  Certified daily
structural liquidity, provision and every quarterly target stay
no-go and are never modelled as publishable.  Nonlinear ML is
rejected: daily samples are a few hundred usable origins with
institutional breaks, monthly samples are 79-114 points, and no
out-of-sample evidence justifies it; the ridge ARDL already covers
regularised linear learning.

Everything is pure Python (statsmodels is not a dependency and no
heavy dependency is added).  Order/parameter selection uses only the
training window handed to ``fit_model`` (BIC for AR orders, Gaussian
log-likelihood for the state-space variance ratios, one-step SSE for
ETS), so appending future data cannot change a fitted model.
Predictors are lagged values known at the forecast origin plus
deterministic calendar features of the origin; future policy
decisions, FX and fiscal flows are unknown and never used.  Break
dummies come only from B13 records flagged dummy-usable, realised
and day-precise.

B24 publishes specifications and full-sample residual diagnostics,
not forecast values.  Whether any model beats the B23 benchmarks is
decided by the B25 rolling-origin backtest; a published forecast
stays no-go until B26.
"""
import math
from datetime import date

from liquiditywatch.comparisons import catalogue
from liquiditywatch.forecast_feasibility import (
    HORIZONS, SEASONAL_PERIOD, _solve, grid_series)

SCHEMA = 1
CLASSIFICATION = "experimental_model_specifications_no_forecast"
DISCLAIMER = (
    "Experimental model specifications only: not an official "
    "forecast and no current-origin future values are published. "
    "Models are estimated for B22 go/conditional targets only; "
    "no-go targets are not modelled. Selection between models and "
    "benchmarks is decided by the B25 rolling-origin backtest, and "
    "a published forecast stays no-go until B26 interval validation.")
MODELS = ("arima", "sarima", "ardl", "var", "state_space",
          "ets_damped")
FAMILIES = (
    ("arima", "ARIMA(p,d,0), p in 1..3, d in 0..1 by BIC inside "
              "training; MA terms omitted (parsimony, pure-Python "
              "estimation stability)"),
    ("sarima", "Seasonal AR: AR(p) plus seasonal lag m (daily 5, "
               "monthly 12), p in 1..2, d in 0..1 by BIC"),
    ("dynamic_regression_ardl",
     "Direct multi-step ARDL/dynamic regression per horizon step: "
     "change over the horizon on own recent changes, lagged "
     "origin-known predictors, origin calendar features and B13 "
     "break dummies; ridge shrinkage on standardised regressors"),
    ("var_bvar", "VAR(1) in differences with ridge (BVAR-style) "
                 "shrinkage on standardised regressors, estimated "
                 "only for complete contemporaneous systems"),
    ("state_space", "Kalman local linear trend; variance ratios by "
                    "Gaussian log-likelihood inside training"),
    ("ets_damped", "Damped Holt trend ETS; alpha/beta/phi by "
                   "one-step SSE inside training"),
    ("ml_nonlinear", "Gradient boosting / random forests / neural "
                     "nets: rejected (see verdict reasons)"),
)
RIDGE_LAMBDA = 10.0
# Economically justified, origin-known predictors.  Policy enters
# only as its level known at the origin (future decisions unknown);
# FX/fiscal future flows are unavailable and never proxied.
PREDICTORS = {
    "aggregate_liquidity/daily:correspondent": (
        "aggregate_liquidity/daily:absorption",
        "aggregate_liquidity/daily:reserve_deviation",
        "interbank_repo/daily:overnight"),
    "derived:implied_reserve_averaging_target": (
        "aggregate_liquidity/daily:correspondent",
        "aggregate_liquidity/daily:absorption"),
    "aggregate_liquidity/daily:absorption": (
        "aggregate_liquidity/daily:correspondent",
        "aggregate_liquidity/daily:reserve_deviation", "policy"),
    "aggregate_liquidity/daily:reserve_deviation": (
        "aggregate_liquidity/daily:correspondent",
        "aggregate_liquidity/daily:absorption",
        "derived:uzonia_policy_spread"),
    "uzonia/daily:rate": (
        "derived:uzonia_policy_spread",
        "aggregate_liquidity/daily:reserve_deviation",
        "interbank_repo/daily:overnight"),
    "derived:uzonia_policy_spread": (
        "aggregate_liquidity/daily:reserve_deviation",
        "aggregate_liquidity/daily:absorption",
        "interbank_repo/daily:overnight"),
    "interbank_deposits/daily:overnight": (
        "derived:uzonia_policy_spread",
        "aggregate_liquidity/daily:correspondent"),
    "interbank_repo/daily:overnight": (
        "derived:uzonia_policy_spread",
        "aggregate_liquidity/daily:correspondent"),
    "factor:monetary_base_stock": (
        "factor:currency_in_circulation_stock",
        "factor:central_government_liabilities_at_cbu",
        "remittances"),
    "factor:currency_in_circulation_stock": (
        "factor:monetary_base_stock", "remittances"),
    "factor:central_government_liabilities_at_cbu": (
        "factor:monetary_base_stock",
        "factor:required_reserve_balance_stock"),
    "factor:required_reserve_balance_stock": (
        "factor:monetary_base_stock",
        "factor:central_government_liabilities_at_cbu"),
    "historical/monthly:turnover_bn_uzs": (
        "historical/monthly:weighted_rate_percent",
        "derived:policy_monthly_mean"),
    "historical/monthly:outstanding_bn_uzs": (
        "historical/monthly:turnover_bn_uzs",
        "derived:policy_monthly_mean"),
    "historical/monthly:weighted_rate_percent": (
        "derived:policy_monthly_mean",
        "historical/monthly:outstanding_bn_uzs"),
    # No validated FX/income predictor in the snapshot: ARDL would
    # collapse to a direct AR, so it is rejected for remittances.
    "remittances": (),
}
# Complete contemporaneous systems only.  Correspondent =
# deviation + implied target exactly, so the implied target is kept
# out of the daily system to avoid an exact identity.
VAR_SYSTEMS = {
    "daily": ("aggregate_liquidity/daily:correspondent",
              "aggregate_liquidity/daily:absorption",
              "aggregate_liquidity/daily:reserve_deviation",
              "uzonia/daily:rate"),
    "monthly": ("factor:monetary_base_stock",
                "factor:currency_in_circulation_stock",
                "factor:central_government_liabilities_at_cbu",
                "factor:required_reserve_balance_stock"),
}
TRANSFORMATIONS = {
    "arima": "levels or first differences, d by BIC",
    "sarima": "levels or first differences, d by BIC, seasonal AR lag",
    "ardl": "direct change over each horizon step (pp for rates, "
            "bn/trillion UZS for stocks/turnover); regressors "
            "standardised inside training",
    "var": "first differences, cumulative-sum back to levels; "
           "regressors standardised inside training",
    "state_space": "levels, local level + stochastic slope",
    "ets_damped": "levels, damped trend",
}


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def _ridge(X, y, lam=RIDGE_LAMBDA):
    """Ridge/OLS via normal equations; intercept unpenalised."""
    k = len(X[0])
    xtx = [[sum(row[i] * row[j] for row in X) for j in range(k)]
           for i in range(k)]
    xty = [sum(row[i] * y[t] for t, row in enumerate(X))
           for i in range(k)]
    for i in range(1, k):
        xtx[i][i] += lam
    return _solve(xtx, xty)


def _fit_rows(X, y, lam=0.0):
    if len(X) < len(X[0]) + 5:
        return None
    beta = _ridge(X, y, lam)
    if beta is None:
        return None
    residuals = [y[t] - sum(b * x for b, x in zip(beta, X[t]))
                 for t in range(len(y))]
    sse = sum(r * r for r in residuals)
    return beta, residuals, sse


def _bic(sse, n, k):
    if sse <= 0 or n <= k:
        return None
    return n * math.log(sse / n) + k * math.log(n)


def _standardise(X):
    """Column means/sds (intercept column 0 untouched)."""
    k = len(X[0])
    means, sds = [0.0], [1.0]
    for j in range(1, k):
        col = [row[j] for row in X]
        mean = sum(col) / len(col)
        sd = math.sqrt(sum((v - mean) ** 2 for v in col) / len(col))
        means.append(mean)
        sds.append(sd if sd > 0 else 1.0)
    Z = [[row[0]] + [(row[j] - means[j]) / sds[j]
                     for j in range(1, k)] for row in X]
    return Z, means, sds


def _apply_standardise(row, means, sds):
    return [row[0]] + [(row[j] - means[j]) / sds[j]
                       for j in range(1, len(row))]


def _break_dummies(periods, breaks):
    """Step dummies for B13 dummy-usable realised day breaks."""
    cols = []
    for break_id, effective in breaks:
        col = [1.0 if period >= effective else 0.0
               for period in periods]
        if 0 < sum(col) < len(col):
            cols.append((break_id, col))
    return cols


def usable_breaks(data, target_id):
    rows = []
    for record in (data.get("structural_breaks") or {}).get(
            "breaks", []):
        if target_id not in record.get("affected_indicators", []):
            continue
        if record.get("status") != "realised":
            continue
        if not (record.get("model_use") or {}).get("dummy"):
            continue
        effective = record.get("effective_date") or ""
        if len(effective) != 10:
            continue
        rows.append((record["id"], effective))
    return rows


# --- ARIMA / SARIMA -------------------------------------------------

def _ar_design(values, p, d, seasonal_lag=0, start=None):
    series = values
    if d:
        series = [None] + [values[i] - values[i - 1]
                           if _finite(values[i])
                           and _finite(values[i - 1]) else None
                           for i in range(1, len(values))]
    max_lag = max(p, seasonal_lag)
    first = start if start is not None else max_lag
    X, y, index = [], [], []
    for t in range(first, len(series)):
        lags = [series[t - lag] for lag in range(1, p + 1)]
        if seasonal_lag:
            lags.append(series[t - seasonal_lag])
        if _finite(series[t]) and all(_finite(v) for v in lags):
            X.append([1.0] + lags)
            y.append(series[t])
            index.append(t)
    return X, y, index, series


def _fit_ar(values, frequency, seasonal):
    m = SEASONAL_PERIOD[frequency] if seasonal else 0
    # Common estimation sample across candidates so BIC compares
    # like with like.
    start = max(3, m) + 1
    best = None
    for d in (0, 1):
        for p in ((1, 2) if seasonal else (1, 2, 3)):
            X, y, _, _ = _ar_design(values, p, d, m, start)
            fit = _fit_rows(X, y)
            if fit is None:
                continue
            beta, residuals, sse = fit
            bic = _bic(sse, len(y), len(beta))
            if bic is None:
                continue
            if best is None or bic < best["bic"]:
                best = {"p": p, "d": d, "seasonal_lag": m,
                        "beta": beta, "bic": bic, "n": len(y),
                        "residuals": residuals}
    return best


def _predict_ar(params, values, steps):
    p, d, m = params["p"], params["d"], params["seasonal_lag"]
    beta = params["beta"]
    series = list(values)
    if d:
        diffs = [None] + [values[i] - values[i - 1]
                          if _finite(values[i])
                          and _finite(values[i - 1]) else None
                          for i in range(1, len(values))]
    else:
        diffs = list(values)
    last_level = next((v for v in reversed(values) if _finite(v)),
                      None)
    if last_level is None:
        return {}
    out, level = {}, last_level
    history = list(diffs)
    for step in range(1, max(steps) + 1):
        lags = [history[-lag] if len(history) >= lag else None
                for lag in range(1, p + 1)]
        if m:
            lags.append(history[-m] if len(history) >= m else None)
        if not all(_finite(v) for v in lags):
            return out
        value = beta[0] + sum(b * v for b, v in zip(beta[1:], lags))
        history.append(value)
        level = level + value if d else value
        if step in steps:
            out[step] = level
    return out


# --- ARDL (direct) ---------------------------------------------------

def _calendar_features(period, frequency):
    if frequency == "daily":
        day = date.fromisoformat(period)
        month_end = (day.replace(day=28).month != day.month
                     or day.day >= 28)
        return [1.0 if day.weekday() == 0 else 0.0,
                1.0 if day.weekday() == 4 else 0.0,
                1.0 if month_end else 0.0]
    month = int(period[5:7])
    return [math.sin(2 * math.pi * month / 12),
            math.cos(2 * math.pi * month / 12),
            1.0 if month == 12 else 0.0]


def _ardl_features(t, periods, values, predictors, frequency,
                   dummy_cols):
    """Features known at origin index t (no future information)."""
    seasonal = SEASONAL_PERIOD[frequency]
    if t < seasonal or not _finite(values[t]):
        return None
    own = [values[t] - values[t - 1] if _finite(values[t - 1])
           else None,
           values[t] - values[t - seasonal]
           if _finite(values[t - seasonal]) else None]
    if not all(_finite(v) for v in own):
        return None
    row = [1.0] + own
    for pid in sorted(predictors):
        series = predictors[pid]
        if not (_finite(series[t]) and _finite(series[t - 1])):
            return None
        row += [series[t], series[t] - series[t - 1]]
    row += _calendar_features(periods[t], frequency)
    row += [col[t] for _, col in dummy_cols]
    return row


def _fit_ardl(periods, values, predictors, frequency, breaks,
              horizon_steps):
    dummy_cols = _break_dummies(periods, breaks)
    fits = {}
    for step in horizon_steps:
        X, y = [], []
        for t in range(len(values) - step):
            if not _finite(values[t + step]):
                continue
            row = _ardl_features(t, periods, values, predictors,
                                 frequency, dummy_cols)
            if row is None:
                continue
            X.append(row)
            y.append(values[t + step] - values[t])
        if len(X) < 40:
            continue
        Z, means, sds = _standardise(X)
        fit = _fit_rows(Z, y, RIDGE_LAMBDA)
        if fit is None:
            continue
        beta, residuals, sse = fit
        fits[step] = {"beta": beta, "means": means, "sds": sds,
                      "n": len(y), "residuals": residuals,
                      "dummy_ids": [bid for bid, _ in dummy_cols]}
    if not fits:
        return None
    return {"steps": fits, "predictors": sorted(predictors)}


def _predict_ardl(params, periods, values, predictors, frequency,
                  breaks, steps):
    dummy_cols = _break_dummies(periods, breaks)
    # Dummy columns must match the fitted set; rebuild by id.
    fitted_ids = None
    for fit in params["steps"].values():
        fitted_ids = fit["dummy_ids"]
    cols = [(bid, col) for bid, col in dummy_cols
            if bid in (fitted_ids or [])]
    if len(cols) != len(fitted_ids or []):
        # A break that was interior in training is all-ones later;
        # reconstruct it as such rather than dropping the column.
        present = {bid for bid, _ in cols}
        for bid in fitted_ids or []:
            if bid not in present:
                cols.append((bid, [1.0] * len(periods)))
        cols.sort(key=lambda item: (fitted_ids or []).index(item[0]))
    t = len(values) - 1
    while t >= 0 and not _finite(values[t]):
        t -= 1
    if t < 0:
        return {}
    row = _ardl_features(t, periods, values, predictors,
                         frequency, cols)
    if row is None:
        return {}
    out = {}
    for step in steps:
        fit = params["steps"].get(step)
        if fit is None:
            continue
        z = _apply_standardise(row, fit["means"], fit["sds"])
        change = sum(b * v for b, v in zip(fit["beta"], z))
        out[step] = values[t] + change
    return out


# --- VAR -------------------------------------------------------------

def _fit_var(target_id, frequency, periods, values, predictors):
    system = VAR_SYSTEMS.get(frequency, ())
    if target_id not in system:
        return None
    series = {pid: (values if pid == target_id
                    else predictors.get(pid)) for pid in system}
    if any(s is None for s in series.values()):
        return None
    X, Y = [], {pid: [] for pid in system}
    for t in range(1, len(values)):
        if not all(_finite(series[pid][t])
                   and _finite(series[pid][t - 1]) for pid in system):
            continue
        X.append([1.0] + [series[pid][t - 1] - series[pid][t - 2]
                          if t >= 2 and _finite(series[pid][t - 2])
                          else None for pid in system])
        if not all(_finite(v) for v in X[-1]):
            X.pop()
            continue
        for pid in system:
            Y[pid].append(series[pid][t] - series[pid][t - 1])
    if len(X) < 60:
        return None
    Z, means, sds = _standardise(X)
    equations = {}
    for pid in system:
        fit = _fit_rows(Z, Y[pid], RIDGE_LAMBDA)
        if fit is None:
            return None
        equations[pid] = {"beta": fit[0], "residuals": fit[1]}
    return {"system": list(system), "equations": equations,
            "means": means, "sds": sds, "n": len(X)}


def _predict_var(params, target_id, values, predictors, steps):
    system = params["system"]
    levels, diffs = {}, {}
    for pid in system:
        series = values if pid == target_id else predictors.get(pid)
        if series is None:
            return {}
        numeric = [(i, v) for i, v in enumerate(series)
                   if _finite(v)]
        if len(numeric) < 2:
            return {}
        levels[pid] = numeric[-1][1]
        diffs[pid] = numeric[-1][1] - numeric[-2][1]
    out = {}
    for step in range(1, max(steps) + 1):
        row = [1.0] + [diffs[pid] for pid in system]
        z = _apply_standardise(row, params["means"], params["sds"])
        new_diffs = {}
        for pid in system:
            beta = params["equations"][pid]["beta"]
            new_diffs[pid] = sum(b * v for b, v in zip(beta, z))
            levels[pid] += new_diffs[pid]
        diffs = new_diffs
        if step in steps:
            out[step] = levels[target_id]
    return out


# --- State space -----------------------------------------------------

def _kalman(values, q_level, q_slope):
    """Local linear trend filter; returns loglik, state, residuals."""
    numeric = [v for v in values if _finite(v)]
    if len(numeric) < 30:
        return None
    scale = max(1.0, sum(abs(v) for v in numeric) / len(numeric))
    level, slope = numeric[0], 0.0
    p00, p01, p11 = scale, 0.0, scale / 100
    loglik, residuals = 0.0, []
    seen = 0
    for value in values:
        # Predict.
        level = level + slope
        p00, p01, p11 = (p00 + 2 * p01 + p11 + q_level * scale,
                         p01 + p11, p11 + q_slope * scale)
        if not _finite(value):
            continue
        innovation = value - level
        variance = p00 + scale * 0.01
        if variance <= 0:
            return None
        if seen >= 10:  # diffuse start excluded from likelihood
            loglik += -0.5 * (math.log(2 * math.pi * variance)
                              + innovation ** 2 / variance)
            residuals.append(innovation)
        gain_level = p00 / variance
        gain_slope = p01 / variance
        level += gain_level * innovation
        slope += gain_slope * innovation
        p00, p01, p11 = ((1 - gain_level) * p00,
                         (1 - gain_level) * p01,
                         p11 - gain_slope * p01)
        seen += 1
    return {"loglik": loglik, "level": level, "slope": slope,
            "residuals": residuals, "scale": scale}


def _fit_state_space(values):
    best = None
    for q_level in (1e-4, 1e-3, 1e-2, 1e-1):
        for q_slope in (0.0, 1e-5, 1e-4, 1e-3):
            result = _kalman(values, q_level, q_slope)
            if result is None:
                continue
            if best is None or result["loglik"] > best["loglik"]:
                best = {**result, "q_level": q_level,
                        "q_slope": q_slope}
    return best


def _predict_state_space(params, values, steps):
    result = _kalman(values, params["q_level"], params["q_slope"])
    if result is None:
        return {}
    return {step: result["level"] + result["slope"] * step
            for step in steps}


# --- ETS damped ------------------------------------------------------

def _ets_run(values, alpha, beta, phi):
    numeric = [v for v in values if _finite(v)]
    if len(numeric) < 30:
        return None
    level, trend = numeric[0], 0.0
    sse, residuals, seen = 0.0, [], 0
    for value in values:
        forecast = level + phi * trend
        if not _finite(value):
            level, trend = forecast, phi * trend
            continue
        error = value - forecast
        if seen >= 10:
            sse += error * error
            residuals.append(error)
        level = forecast + alpha * error
        trend = phi * trend + alpha * beta * error
        seen += 1
    return {"sse": sse, "level": level, "trend": trend,
            "residuals": residuals}


def _fit_ets(values):
    best = None
    for alpha in (0.1, 0.3, 0.5, 0.7, 0.9):
        for beta in (0.01, 0.05, 0.1, 0.2):
            for phi in (0.85, 0.9, 0.95, 0.98):
                result = _ets_run(values, alpha, beta, phi)
                if result is None:
                    continue
                if best is None or result["sse"] < best["sse"]:
                    best = {**result, "alpha": alpha, "beta": beta,
                            "phi": phi}
    return best


def _predict_ets(params, values, steps):
    result = _ets_run(values, params["alpha"], params["beta"],
                      params["phi"])
    if result is None:
        return {}
    phi = params["phi"]
    return {step: result["level"] + result["trend"] * phi
            * (1 - phi ** step) / (1 - phi) for step in steps}


# --- Unified fit/predict ----------------------------------------------

def fit_model(model, target_id, frequency, periods, values,
              predictors, breaks, horizon_steps):
    """Fit on the training window only; None means unavailable."""
    if model == "arima":
        params = _fit_ar(values, frequency, seasonal=False)
    elif model == "sarima":
        params = _fit_ar(values, frequency, seasonal=True)
    elif model == "ardl":
        if not predictors:
            return None
        params = _fit_ardl(periods, values, predictors, frequency,
                           breaks, horizon_steps)
    elif model == "var":
        params = _fit_var(target_id, frequency, periods, values,
                          predictors)
    elif model == "state_space":
        params = _fit_state_space(values)
    elif model == "ets_damped":
        params = _fit_ets(values)
    else:
        raise ValueError(f"Unknown model: {model}")
    if params is None:
        return None
    return {"model": model, "params": params}


def predict_model(fitted, target_id, frequency, periods, values,
                  predictors, breaks, steps):
    """Forecasts at the requested steps from origin = last period."""
    if fitted is None:
        return {}
    model, params = fitted["model"], fitted["params"]
    if model in ("arima", "sarima"):
        return _predict_ar(params, values, steps)
    if model == "ardl":
        return _predict_ardl(params, periods, values, predictors,
                             frequency, breaks, steps)
    if model == "var":
        return _predict_var(params, target_id, values, predictors,
                            steps)
    if model == "state_space":
        return _predict_state_space(params, values, steps)
    return _predict_ets(params, values, steps)


def aligned_predictors(data, research, entries, target_id, periods,
                       predictor_ids):
    """Predictor values aligned to the target period grid."""
    out = {}
    for pid in predictor_ids:
        entry = entries.get(pid)
        if entry is None:
            continue
        grid = dict(grid_series(data, research, entry))
        out[pid] = [grid.get(period) for period in periods]
    return out


def _residual_diagnostics(residuals):
    if not residuals:
        return {"n": 0, "rmse": None, "lag1_autocorr": None}
    rmse = math.sqrt(sum(r * r for r in residuals) / len(residuals))
    mean = sum(residuals) / len(residuals)
    denom = sum((r - mean) ** 2 for r in residuals)
    lag1 = (sum((residuals[i] - mean) * (residuals[i - 1] - mean)
                for i in range(1, len(residuals))) / denom
            if denom > 0 and len(residuals) > 2 else None)
    return {"n": len(residuals), "rmse": round(rmse, 6),
            "lag1_autocorr": round(lag1, 6) if lag1 is not None
            else None}


def _spec_summary(model, fitted):
    if fitted is None:
        return {"status": "unavailable_insufficient_training_data"}
    params = fitted["params"]
    if model in ("arima", "sarima"):
        return {"status": "estimated", "p": params["p"],
                "d": params["d"],
                "seasonal_lag": params["seasonal_lag"],
                "bic": round(params["bic"], 3), "n": params["n"],
                "residuals": _residual_diagnostics(
                    params["residuals"])}
    if model == "ardl":
        first = min(params["steps"])
        return {"status": "estimated",
                "predictors": params["predictors"],
                "ridge_lambda": RIDGE_LAMBDA,
                "steps_fitted": sorted(params["steps"]),
                "n_first_step": params["steps"][first]["n"],
                "residuals_first_step": _residual_diagnostics(
                    params["steps"][first]["residuals"])}
    if model == "var":
        return {"status": "estimated", "system": params["system"],
                "ridge_lambda": RIDGE_LAMBDA, "n": params["n"]}
    if model == "state_space":
        return {"status": "estimated", "q_level": params["q_level"],
                "q_slope": params["q_slope"],
                "residuals": _residual_diagnostics(
                    params["residuals"])}
    return {"status": "estimated", "alpha": params["alpha"],
            "beta": params["beta"], "phi": params["phi"],
            "residuals": _residual_diagnostics(params["residuals"])}


def family_verdicts(target, decisions):
    """Accepted/rejected per family, with reasons, for one target."""
    research_only = not any(d == "go_research"
                            for d in decisions.values())
    accepted = ("accepted_research_only" if research_only
                else "accepted_for_backtest")
    verdicts = {}
    for family, _ in FAMILIES:
        if family in ("arima", "sarima", "state_space",
                      "ets_damped"):
            verdicts[family] = {"verdict": accepted, "reason": None}
        elif family == "dynamic_regression_ardl":
            if PREDICTORS.get(target["id"]):
                verdicts[family] = {"verdict": accepted,
                                    "reason": None}
            else:
                verdicts[family] = {
                    "verdict": "rejected",
                    "reason": "no_validated_origin_known_predictors"}
        elif family == "var_bvar":
            if target["id"] in VAR_SYSTEMS.get(
                    target["frequency"], ()):
                verdicts[family] = {"verdict": accepted,
                                    "reason": None}
            else:
                verdicts[family] = {
                    "verdict": "rejected",
                    "reason": "no_complete_contemporaneous_system_"
                              "or_timing_mismatch"}
        else:  # ml_nonlinear
            verdicts[family] = {
                "verdict": "rejected",
                "reason": "sample_too_small_with_breaks_no_oos_"
                          "justification_ridge_ardl_covers_linear"}
    return verdicts


def build_models(data, research, feasibility):
    entries = {e["id"]: e for e in catalogue(data, research)}
    targets, excluded = [], []
    for target in feasibility.get("targets", []):
        decisions = {label: row["decision"] for label, row in
                     target["decisions"].items()}
        if not any(d in ("go_research", "conditional_research")
                   for d in decisions.values()):
            excluded.append({
                "id": target["id"], "role": target["role"],
                "decisions": decisions,
                "verdict": "rejected_b22_no_go_not_modelled"})
            continue
        entry = entries.get(target["id"])
        if entry is None:
            excluded.append({
                "id": target["id"], "role": target["role"],
                "decisions": decisions,
                "verdict": "unavailable_not_in_snapshot"})
            continue
        grid = grid_series(data, research, entry)
        periods = [p for p, _ in grid]
        values = [v for _, v in grid]
        predictor_ids = list(PREDICTORS.get(target["id"], ()))
        # VAR system members are needed as predictors too.
        for pid in VAR_SYSTEMS.get(target["frequency"], ()):
            if pid != target["id"] and pid not in predictor_ids:
                predictor_ids.append(pid)
        predictors = aligned_predictors(
            data, research, entries, target["id"], periods,
            predictor_ids)
        ardl_predictors = {pid: predictors[pid]
                           for pid in PREDICTORS.get(target["id"], ())
                           if pid in predictors}
        breaks = usable_breaks(data, target["id"])
        steps = [h["steps"] for h in HORIZONS[target["frequency"]]]
        specs = {}
        for model in MODELS:
            model_predictors = (ardl_predictors if model == "ardl"
                                else predictors)
            fitted = fit_model(model, target["id"],
                               target["frequency"], periods, values,
                               model_predictors, breaks, steps)
            specs[model] = _spec_summary(model, fitted)
        targets.append({
            "id": target["id"], "names": target["names"],
            "role": target["role"], "frequency": target["frequency"],
            "unit": target["unit"], "decisions": decisions,
            "predictors": list(PREDICTORS.get(target["id"], ())),
            "break_dummies": [bid for bid, _ in breaks],
            "family_verdicts": family_verdicts(target, decisions),
            "specifications": specs,
        })
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:forecast_models",
        "classification": CLASSIFICATION,
        "disclaimer": DISCLAIMER,
        "families": [{"id": family, "description": description}
                     for family, description in FAMILIES],
        "models": list(MODELS),
        "transformations": TRANSFORMATIONS,
        "ridge_lambda": RIDGE_LAMBDA,
        "predictor_rule": (
            "lagged origin-known values plus origin calendar "
            "features only; future policy/FX/fiscal flows unknown "
            "and never used; break dummies only B13 dummy-usable "
            "realised day-precise records"),
        "selection_rule": (
            "order/parameters selected inside each training window "
            "only (BIC, Gaussian log-likelihood, one-step SSE); "
            "model-vs-benchmark selection is B25"),
        "targets": targets,
        "excluded": excluded,
        "current_origin_forecast_values": "not_published",
        "published_forecast": "unavailable_no_go_until_b26",
    }
    result["summary"] = {
        "targets_modelled": len(targets),
        "targets_excluded": len(excluded),
        "models": list(MODELS),
        "estimated_specifications": sum(
            1 for t in targets for s in t["specifications"].values()
            if s["status"] == "estimated"),
        "current_origin_forecast_values": "not_published",
        "published_forecast": result["published_forecast"],
    }
    return result


def summary(models):
    return models["summary"]


def validate_models(models, data, research, feasibility,
                    previous=None):
    if models.get("schema") != SCHEMA:
        raise ValueError("Forecast model schema mismatch")
    if models.get("classification") != CLASSIFICATION:
        raise ValueError("Models must stay experimental")
    if "no current-origin future values are published" not in \
            models.get("disclaimer", ""):
        raise ValueError("Model disclaimer missing")
    if models.get("current_origin_forecast_values") != \
            "not_published":
        raise ValueError("Current-origin forecast values published")
    rebuilt = build_models(data, research, feasibility)
    if models != rebuilt:
        raise ValueError("Models do not recompute from snapshot")
    for target in models["targets"]:
        if not any(d in ("go_research", "conditional_research")
                   for d in target["decisions"].values()):
            raise ValueError(f"No-go target modelled: {target['id']}")
    if previous:
        old_ids = {t["id"] for t in previous.get("targets", [])}
        new_ids = {t["id"] for t in models["targets"]}
        if not old_ids <= new_ids:
            raise ValueError("Model target coverage regressed")
    return True
