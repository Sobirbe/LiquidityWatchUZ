"""Forecast benchmarks (B23): parsimonious reference methods.

Pure, reproducible benchmark functions plus preliminary rolling-origin
diagnostics.  This is not the B25 backtest and it publishes no
current-origin forecast values: the snapshot stores only historical
diagnostic errors, so nothing here can be read as a forecast.

Methods (parameters fixed in advance, never tuned on evaluation
data): last value, mean, moving average (daily 20 / monthly 6 /
quarterly 4 observations), seasonal naive (5 / 12 / 4), drift,
damped drift (phi 0.9), simple exponential smoothing (alpha chosen
by one-step SSE inside each training window only) and AR(1) with
intercept (unavailable when the estimated root is explosive).
statsmodels is not a dependency; everything is pure Python.

Rolling diagnostics use an expanding window, origins every 5 daily
observations (monthly/quarterly every period), exact observation-step
horizons from B22, and skip origins whose target is missing -- blank
is never zero.  Training uses only observations up to the origin.
Because no real-time vintage archive exists, diagnostics are
pseudo-real-time on final revised data.  MASE uses the in-sample
seasonal-naive MAE of each training window as its denominator.
Only B22 go/conditional targets are evaluated; no-go, valuation,
proxy and decision-variable targets are listed as excluded.
"""
import math

from liquiditywatch.comparisons import catalogue
from liquiditywatch.forecast_feasibility import (
    CRITERIA, HORIZONS, SEASONAL_PERIOD, grid_series)

SCHEMA = 1
CLASSIFICATION = "experimental_benchmark_diagnostics_no_forecast"
DISCLAIMER = (
    "Experimental benchmark diagnostics only: not an official "
    "forecast, not the B25 backtest, and no current-origin future "
    "values are published. Rolling errors are pseudo-real-time on "
    "final revised data because no vintage archive is stored. "
    "Lowest-MAE labels are descriptive, not model selection.")
METHODS = ("last", "mean", "moving_average", "seasonal_naive",
           "drift", "damped_drift", "ses", "ar1")
FORMULAS = {
    "last": "yhat(T+h) = y(T), last numeric training value",
    "mean": "yhat(T+h) = mean of numeric training values",
    "moving_average": "yhat(T+h) = mean of last W numeric values "
                      "(W daily 20, monthly 6, quarterly 4)",
    "seasonal_naive": "yhat(T+h) = y(T+h-m*ceil(h/m)), m = seasonal "
                      "period (5/12/4); missing lag = unavailable",
    "drift": "yhat(T+h) = y(T) + h*(y(T)-y(first))/(T-first)",
    "damped_drift": "drift increment damped by phi=0.9 per step: "
                    "y(T) + slope*phi*(1-phi^h)/(1-phi)",
    "ses": "simple exponential smoothing, flat level; alpha from "
           "0.05..0.95 by one-step SSE inside training window only",
    "ar1": "y(t)=c+phi*y(t-1) by OLS on consecutive numeric pairs; "
           "unavailable if |phi|>=0.999",
}
MA_WINDOW = {"daily": 20, "monthly": 6, "quarterly": 4}
ORIGIN_STRIDE = {"daily": 5, "monthly": 1, "quarterly": 1}
SES_ALPHAS = tuple(i / 20 for i in range(1, 20))
DAMPING_PHI = 0.9


def _numeric(train):
    return [(i, v) for i, v in enumerate(train)
            if isinstance(v, (int, float)) and math.isfinite(v)]


def _result(method, values, parameters=None):
    status = "available" if values and all(
        isinstance(v, (int, float)) and math.isfinite(v)
        for v in values) else "unavailable"
    return {"method": method, "values": values,
            "parameters": parameters or {}, "status": status}


def forecast_last(train, horizon):
    numeric = _numeric(train)
    if not numeric:
        return _result("last", [None] * horizon)
    return _result("last", [numeric[-1][1]] * horizon,
                   {"last_index": numeric[-1][0]})


def forecast_mean(train, horizon):
    numeric = [v for _, v in _numeric(train)]
    if not numeric:
        return _result("mean", [None] * horizon)
    return _result("mean", [sum(numeric) / len(numeric)] * horizon,
                   {"n": len(numeric)})


def forecast_moving_average(train, horizon, window):
    numeric = [v for _, v in _numeric(train)]
    if len(numeric) < window:
        return _result("moving_average", [None] * horizon,
                       {"window": window, "n": len(numeric)})
    value = sum(numeric[-window:]) / window
    return _result("moving_average", [value] * horizon,
                   {"window": window})


def forecast_seasonal_naive(train, horizon, period):
    values = []
    n = len(train)
    for step in range(1, horizon + 1):
        index = n + step - period * math.ceil(step / period) - 1
        value = train[index] if 0 <= index < n else None
        values.append(value if isinstance(value, (int, float))
                      and math.isfinite(value) else None)
    return _result("seasonal_naive", values, {"period": period})


def _drift_slope(train):
    numeric = _numeric(train)
    if len(numeric) < 2 or numeric[-1][0] == numeric[0][0]:
        return None, None
    slope = (numeric[-1][1] - numeric[0][1]) / \
        (numeric[-1][0] - numeric[0][0])
    return numeric[-1][1], slope


def forecast_drift(train, horizon):
    last, slope = _drift_slope(train)
    if slope is None:
        return _result("drift", [None] * horizon)
    return _result("drift",
                   [last + slope * step
                    for step in range(1, horizon + 1)],
                   {"slope_per_step": slope})


def forecast_damped_drift(train, horizon, phi=DAMPING_PHI):
    last, slope = _drift_slope(train)
    if slope is None:
        return _result("damped_drift", [None] * horizon,
                       {"phi": phi})
    return _result(
        "damped_drift",
        [last + slope * phi * (1 - phi ** step) / (1 - phi)
         for step in range(1, horizon + 1)],
        {"slope_per_step": slope, "phi": phi})


def _ses_level(values, alpha):
    level = values[0]
    sse = 0.0
    for value in values[1:]:
        error = value - level
        sse += error * error
        level += alpha * error
    return level, sse


def forecast_ses(train, horizon, alphas=SES_ALPHAS):
    numeric = [v for _, v in _numeric(train)]
    if len(numeric) < 3:
        return _result("ses", [None] * horizon)
    best = None
    for alpha in alphas:
        level, sse = _ses_level(numeric, alpha)
        if best is None or sse < best[1]:
            best = (level, sse, alpha)
    level, sse, alpha = best
    return _result("ses", [level] * horizon,
                   {"alpha": alpha,
                    "one_step_sse": sse,
                    "alpha_selected_inside_training_only": True})


def forecast_ar1(train, horizon):
    pairs = [(train[i - 1], train[i]) for i in range(1, len(train))
             if isinstance(train[i - 1], (int, float))
             and isinstance(train[i], (int, float))
             and math.isfinite(train[i - 1])
             and math.isfinite(train[i])]
    numeric = _numeric(train)
    if len(pairs) < 10 or not numeric:
        return _result("ar1", [None] * horizon, {"pairs": len(pairs)})
    n = len(pairs)
    mx = sum(x for x, _ in pairs) / n
    my = sum(y for _, y in pairs) / n
    denom = sum((x - mx) ** 2 for x, _ in pairs)
    if denom <= 0:
        return _result("ar1", [None] * horizon, {"pairs": n})
    phi = sum((x - mx) * (y - my) for x, y in pairs) / denom
    intercept = my - phi * mx
    if abs(phi) >= 0.999:
        return _result("ar1", [None] * horizon,
                       {"phi": phi, "intercept": intercept,
                        "status_reason": "explosive_root"})
    values, level = [], numeric[-1][1]
    for _ in range(horizon):
        level = intercept + phi * level
        values.append(level)
    return _result("ar1", values,
                   {"phi": phi, "intercept": intercept, "pairs": n})


def benchmark_forecasts(train, horizon, frequency):
    """All benchmark forecasts from one training window.

    ``train`` is a list of float|None on the eligible-period grid.
    Nothing after the training window can influence the result.
    """
    return {
        "last": forecast_last(train, horizon),
        "mean": forecast_mean(train, horizon),
        "moving_average": forecast_moving_average(
            train, horizon, MA_WINDOW[frequency]),
        "seasonal_naive": forecast_seasonal_naive(
            train, horizon, SEASONAL_PERIOD[frequency]),
        "drift": forecast_drift(train, horizon),
        "damped_drift": forecast_damped_drift(train, horizon),
        "ses": forecast_ses(train, horizon),
        "ar1": forecast_ar1(train, horizon),
    }


def _seasonal_scale(train, period):
    diffs = [abs(train[i] - train[i - period])
             for i in range(period, len(train))
             if isinstance(train[i], (int, float))
             and isinstance(train[i - period], (int, float))]
    return sum(diffs) / len(diffs) if diffs else None


def rolling_diagnostics(grid, frequency):
    """Preliminary expanding-window rolling-origin diagnostics."""
    values = [v for _, v in grid]
    periods = [p for p, _ in grid]
    horizons = HORIZONS[frequency]
    max_horizon = max(h["steps"] for h in horizons)
    min_train = CRITERIA["min_train"][frequency]
    stride = ORIGIN_STRIDE[frequency]
    errors = {(method, h["label"]): []
              for method in METHODS for h in horizons}
    scaled = {(method, h["label"]): []
              for method in METHODS for h in horizons}
    directional = {(method, h["label"]): [0, 0]
                   for method in METHODS for h in horizons}
    origins = []
    for origin in range(min_train - 1,
                        len(values) - max_horizon, stride):
        train = values[:origin + 1]
        numeric_train = [v for v in train if v is not None]
        if len(numeric_train) < min_train:
            continue
        forecasts = benchmark_forecasts(train, max_horizon, frequency)
        scale = _seasonal_scale(train, SEASONAL_PERIOD[frequency])
        last = numeric_train[-1]
        origins.append(periods[origin])
        for horizon in horizons:
            step = horizon["steps"]
            actual = values[origin + step]
            if actual is None:
                continue
            for method in METHODS:
                forecast = forecasts[method]["values"][step - 1]
                if forecast is None:
                    continue
                error = forecast - actual
                key = (method, horizon["label"])
                errors[key].append(error)
                if scale:
                    scaled[key].append(abs(error) / scale)
                if actual != last and forecast != last:
                    directional[key][1] += 1
                    if (forecast - last) * (actual - last) > 0:
                        directional[key][0] += 1
    rows = []
    for horizon in horizons:
        for method in METHODS:
            key = (method, horizon["label"])
            errs = errors[key]
            if not errs:
                rows.append({
                    "method": method, "horizon": horizon["label"],
                    "steps": horizon["steps"], "n_origins": 0,
                    "mae": None, "rmse": None, "mase": None,
                    "bias": None, "directional_accuracy": None,
                    "status": "unavailable_no_evaluable_origins"})
                continue
            correct, total = directional[key]
            rows.append({
                "method": method, "horizon": horizon["label"],
                "steps": horizon["steps"], "n_origins": len(errs),
                "mae": round(sum(abs(e) for e in errs) / len(errs), 6),
                "rmse": round(math.sqrt(
                    sum(e * e for e in errs) / len(errs)), 6),
                "mase": round(sum(scaled[key]) / len(scaled[key]), 6)
                if scaled[key] else None,
                "bias": round(sum(errs) / len(errs), 6),
                "directional_accuracy": round(correct / total, 6)
                if total else None,
                "directional_n": total,
                "status": "preliminary_diagnostic",
            })
    return {
        "min_train": min_train, "origin_stride": stride,
        "origin_rule": "method-available origins; n_origins shown "
                       "per row; lowest-MAE label only among "
                       "full-sample methods for that horizon",
        "origins": len(origins),
        "first_origin": origins[0] if origins else None,
        "last_origin": origins[-1] if origins else None,
        "rows": rows,
    }


def build_benchmarks(data, research, feasibility):
    entries = {e["id"]: e for e in catalogue(data, research)}
    targets, excluded = [], []
    for target in feasibility.get("targets", []):
        decisions = {label: row["decision"]
                     for label, row in target["decisions"].items()}
        if not any(d in ("go_research", "conditional_research")
                   for d in decisions.values()):
            excluded.append({
                "id": target["id"], "role": target["role"],
                "decisions": decisions,
                "reason": "b22_no_go_or_not_a_forecast_target"})
            continue
        entry = entries.get(target["id"])
        if entry is None:
            excluded.append({
                "id": target["id"], "role": target["role"],
                "decisions": decisions,
                "reason": "unavailable_not_in_snapshot"})
            continue
        grid = grid_series(data, research, entry)
        diagnostics = rolling_diagnostics(grid, target["frequency"])
        lowest = {}
        for horizon in HORIZONS[target["frequency"]]:
            rows = [r for r in diagnostics["rows"]
                    if r["horizon"] == horizon["label"]
                    and r["mae"] is not None]
            if rows:
                # Lowest-MAE only among full-sample methods, so a
                # method unavailable in hard windows (AR(1)
                # explosive) cannot win on an easier subset.
                full = max(r["n_origins"] for r in rows)
                rows = [r for r in rows if r["n_origins"] == full]
            if rows:
                best = min(rows, key=lambda r: r["mae"])
                lowest[horizon["label"]] = {
                    "method": best["method"], "mae": best["mae"],
                    "n_origins": best["n_origins"],
                    "label": "lowest_mae_descriptive_not_selection"}
        targets.append({
            "id": target["id"], "names": target["names"],
            "role": target["role"], "frequency": target["frequency"],
            "unit": target["unit"], "decisions": decisions,
            "diagnostics": diagnostics,
            "lowest_mae": lowest,
        })
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:forecast_benchmarks",
        "classification": CLASSIFICATION,
        "disclaimer": DISCLAIMER,
        "methods": [{"id": method, "formula": FORMULAS[method]}
                    for method in METHODS],
        "parameters_fixed_in_advance": {
            "moving_average_window": MA_WINDOW,
            "seasonal_period": SEASONAL_PERIOD,
            "origin_stride": ORIGIN_STRIDE,
            "ses_alpha_grid": list(SES_ALPHAS),
            "damped_drift_phi": DAMPING_PHI,
            "min_train": CRITERIA["min_train"],
        },
        "targets": targets,
        "excluded": excluded,
        "current_origin_forecast_values": "not_published",
        "published_forecast": "unavailable_no_go_until_b25_b26",
    }
    result["summary"] = {
        "targets_evaluated": len(targets),
        "targets_excluded": len(excluded),
        "methods": list(METHODS),
        "diagnostic_rows": sum(
            len(t["diagnostics"]["rows"]) for t in targets),
        "current_origin_forecast_values": "not_published",
        "published_forecast": result["published_forecast"],
    }
    return result


def summary(benchmarks):
    return benchmarks["summary"]


def validate_benchmarks(benchmarks, data, research, feasibility,
                        previous=None):
    if benchmarks.get("schema") != SCHEMA:
        raise ValueError("Forecast benchmark schema mismatch")
    if benchmarks.get("classification") != CLASSIFICATION:
        raise ValueError("Benchmarks must stay experimental")
    if "no current-origin future values are published" not in \
            benchmarks.get("disclaimer", ""):
        raise ValueError("Benchmark disclaimer missing")
    if benchmarks.get("current_origin_forecast_values") != \
            "not_published":
        raise ValueError("Current-origin forecast values published")
    rebuilt = build_benchmarks(data, research, feasibility)
    if benchmarks != rebuilt:
        raise ValueError("Benchmarks do not recompute from snapshot")
    for target in benchmarks["targets"]:
        if not any(d in ("go_research", "conditional_research")
                   for d in target["decisions"].values()):
            raise ValueError(
                f"No-go target evaluated: {target['id']}")
        for row in target["diagnostics"]["rows"]:
            if row["mae"] is not None and row["n_origins"] <= 0:
                raise ValueError("Diagnostic without origins")
    if previous:
        old_ids = {t["id"] for t in previous.get("targets", [])}
        new_ids = {t["id"] for t in benchmarks["targets"]}
        if not old_ids <= new_ids:
            raise ValueError("Benchmark target coverage regressed")
    return True
