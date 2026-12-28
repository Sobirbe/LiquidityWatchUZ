"""Forecast publication: eligible projections with intervals.

Only cells marked eligible after backtesting are published: targets
approved for forecast research whose chosen method (benchmark
retained in every genuine case) passed interval validation.
Conditional complex-model selections stay research-only and are
listed as suppressed from the headline; daily structural liquidity,
provision and quarterly targets stay unavailable -- never
zero-filled.

Central values come from the chosen benchmark fitted on all data up
to the origin (last published daily observation).  Bands are
split-conformal style: quantiles of the chosen method's
rolling-origin backtest errors (forecast minus actual, known by
the current origin), at 50/80/95%.  Suppression rules are stated in advance in
``SUPPRESSION``: stale origin, too few past errors, 80% coverage
outside [0.65, 0.95], 50% coverage outside [0.25, 0.75], 80% width
above six times backtest MAE, or recent-half MAE more than twice
the earlier half suppress the interval.  A stale origin suppresses
the whole projection, and so does a level shift from the last
observation: the central value more than six times backtest MAE
away from the last observed value, or outside the 95% band with
that distance above three times MAE (the last observation has
moved to a level the model does not describe, so publishing a
central value far from it would mislead).

Horizons are observation steps (7d = 5, 30d = 21 published daily
observations).  The estimated target date adds that many Monday-
Friday business days to the origin; Uzbek public holidays are not
in the calendar, so the actual step-th published observation may
fall later.  Everything is labelled a LiquidityWatch model
projection, not an official CBU statistic or forecast.
"""
import hashlib
import json
import math
from datetime import date, timedelta

from liquiditywatch.comparisons import catalogue
from liquiditywatch.forecast_backtest import (
    INTERVAL_LEVELS, ORIGIN_STRIDE, _quantile)
from liquiditywatch.forecast_benchmarks import benchmark_forecasts
from liquiditywatch.forecast_feasibility import (
    CRITERIA, HORIZONS, grid_series)

SCHEMA = 1
CLASSIFICATION = "model_projection_not_official"
DISCLAIMER = (
    "LiquidityWatch model projection, not an official Central Bank "
    "statistic or forecast. Only targets that passed backtesting "
    "with validated intervals are published; "
    "conditional models are research-only and daily structural "
    "liquidity stays unavailable while blank provision collapses "
    "coverage. Bands are conformal quantiles of past rolling-origin "
    "errors on pseudo-real-time final data (no vintage archive).")
SUPPRESSION = {
    "max_origin_age_days": 7,
    "min_past_errors": 30,
    "coverage_80_range": [0.65, 0.95],
    "coverage_50_range": [0.25, 0.75],
    "max_width80_mae_multiple": 6.0,
    "max_recent_half_mae_ratio": 2.0,
    "level_shift_max_mae_multiple": 6.0,
    "level_shift_outside_band_mae_multiple": 3.0,
    "rule": ("suppress the whole projection if the origin is "
             "older than 7 calendar days at release, or if the "
             "central value sits more than 6x backtest MAE from "
             "the last observed value, or the last observed value "
             "lies outside the 95% band and that distance exceeds "
             "3x MAE (level shift from the last observation); "
             "suppress the interval if past errors <30, backtest "
             "80% coverage outside [0.65,0.95], 50% coverage "
             "outside [0.25,0.75], 80% width >6x MAE, or "
             "recent-half MAE >2x earlier half"),
}
STEP_LABELS = {h["label"]: h for h in HORIZONS["daily"]}


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def add_business_days(origin, steps):
    """Origin + steps Mon-Fri days (holidays not modelled)."""
    day = date.fromisoformat(origin)
    remaining = steps
    while remaining:
        day += timedelta(days=1)
        if day.weekday() < 5:
            remaining -= 1
    return day.isoformat()


def _input_hash(periods, values):
    payload = json.dumps(
        [[p, v] for p, v in zip(periods, values)],
        separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def _interval_verdict(row, errors):
    """Apply pre-stated suppression rules to one published cell."""
    reasons = []
    if len(errors) < SUPPRESSION["min_past_errors"]:
        reasons.append("insufficient_past_errors")
    coverage = row.get("coverage") or {}
    for level, key in ((80, "coverage_80_range"),
                       (50, "coverage_50_range")):
        cell = coverage.get(str(level)) or {}
        low, high = SUPPRESSION[key]
        if cell.get("coverage") is None or \
                not low <= cell["coverage"] <= high:
            reasons.append(f"coverage_{level}_outside_range")
    mae = row.get("mae")
    width = row.get("mean_width_80")
    if mae and width and width > \
            SUPPRESSION["max_width80_mae_multiple"] * mae:
        reasons.append("interval_too_wide_vs_mae")
    if len(errors) >= 20:
        half = len(errors) // 2
        early = sum(abs(e) for e in errors[:half]) / half
        recent = sum(abs(e) for e in errors[half:]) / \
            (len(errors) - half)
        if early > 0 and recent / early > \
                SUPPRESSION["max_recent_half_mae_ratio"]:
            reasons.append("recent_error_deterioration")
    return reasons


def _level_shift(central, last_observed, mae, bands):
    """Level-shift diagnostics and verdict for one cell.

    Returns (diagnostics, suppressed).  ``last_inside_band_95`` is
    None when no 95% band was computed (interval suppressed), in
    which case only the 6x-MAE arm of the rule can fire.
    """
    distance = abs(central - last_observed) \
        if _finite(central) and _finite(last_observed) else None
    mae_multiple = distance / mae \
        if distance is not None and _finite(mae) and mae > 0 else None
    band95 = (bands or {}).get("95") or {}
    last_inside = (band95["low"] <= last_observed <= band95["high"]
                   if _finite(last_observed)
                   and _finite(band95.get("low"))
                   and _finite(band95.get("high")) else None)
    suppressed = False
    if distance is not None and _finite(mae) and mae >= 0:
        suppressed = (
            distance > SUPPRESSION["level_shift_max_mae_multiple"]
            * mae
            or (last_inside is False and distance >
                SUPPRESSION["level_shift_outside_band_mae_multiple"]
                * mae))
    diagnostics = {
        "distance": round(distance, 6)
        if distance is not None else None,
        "mae_multiple": round(mae_multiple, 6)
        if mae_multiple is not None else None,
        "last_inside_band_95": last_inside,
    }
    return diagnostics, suppressed


def _past_errors(values, method, step, origin_index):
    max_step = max(h["steps"] for h in HORIZONS["daily"])
    min_train = CRITERIA["min_train"]["daily"]
    errors = []
    for origin in range(min_train - 1,
                        len(values) - max_step,
                        ORIGIN_STRIDE["daily"]):
        if origin + step > origin_index:
            break
        train = values[:origin + 1]
        if len([v for v in train if _finite(v)]) < min_train:
            continue
        actual = values[origin + step]
        if not _finite(actual):
            continue
        forecast = benchmark_forecasts(
            train, step, "daily")[method]["values"][step - 1]
        if _finite(forecast):
            errors.append(forecast - actual)
    return errors


def build_publication(data, research, feasibility, backtest):
    entries = {e["id"]: e for e in catalogue(data, research)}
    asof = feasibility.get("asof")
    forecasts, suppressed = [], []
    for target in backtest.get("targets", []):
        for label, selection in target["selections"].items():
            if selection["eligibility"] != "eligible_for_b26":
                if selection["complex_model_selected"]:
                    suppressed.append({
                        "id": target["id"], "horizon": label,
                        "method": selection["chosen_method"],
                        "status": "research_only_conditional",
                        "reason": ("conditional target; complex-model "
                                   "selection is not published as a "
                                   "headline projection")})
                continue
            entry = entries[target["id"]]
            grid = grid_series(data, research, entry)
            periods = [p for p, _ in grid]
            values = [v for _, v in grid]
            numeric = [(p, v) for p, v in grid if _finite(v)]
            origin, last_value = numeric[-1]
            origin_index = periods.index(origin)
            train = values[:origin_index + 1]
            step = STEP_LABELS[label]["steps"]
            method = selection["chosen_method"]
            if selection["chosen_kind"] != "benchmark":
                suppressed.append({
                    "id": target["id"], "horizon": label,
                    "method": method,
                    "status": "suppressed_complex_headline",
                    "reason": "headline publishes benchmarks only"})
                continue
            bench = benchmark_forecasts(train, step, "daily")[method]
            central = bench["values"][step - 1]
            # Past errors of the chosen benchmark under the exact
            # backtest origin protocol (expanding, stride 5, min
            # train 250), known by the current origin only.
            # Benchmarks need no predictors, so this replicates the
            # backtest records for the chosen method without
            # refitting advanced models.
            errors = _past_errors(values, method, step, origin_index)
            row = next(r for r in target["rows"]
                       if r["method"] == method
                       and r["horizon"] == label)
            age = (date.fromisoformat(asof)
                   - date.fromisoformat(origin)).days \
                if asof else None
            reasons = _interval_verdict(row, errors)
            stale = age is None or \
                age > SUPPRESSION["max_origin_age_days"]
            bands = {}
            if not reasons and _finite(central):
                ordered = sorted(errors)
                for level in INTERVAL_LEVELS:
                    tail = (1 - level / 100) / 2
                    bands[str(level)] = {
                        "low": round(
                            central + _quantile(ordered, tail), 6),
                        "high": round(
                            central + _quantile(ordered, 1 - tail), 6),
                        "backtest_coverage": row["coverage"]
                        [str(level)]["coverage"],
                        "backtest_coverage_n": row["coverage"]
                        [str(level)]["n"],
                    }
            level_shift, shifted = _level_shift(
                central, last_value, row.get("mae"), bands)
            status = ("suppressed_stale_origin" if stale else
                      "suppressed_level_shift" if shifted else
                      "published" if bands else
                      "suppressed_unreliable_interval")
            suppression_reasons = (
                (["stale_origin"] if stale else [])
                + (["level_shift_from_last_observation"]
                   if shifted else [])
                + ([] if stale else reasons))
            forecasts.append({
                "id": target["id"], "names": target["names"],
                "unit": target["unit"], "frequency": "daily",
                "horizon": label, "steps": step,
                "step_definition": (
                    f"{step} published daily observations after the "
                    "origin (7d=5, 30d=21)"),
                "origin": origin, "origin_age_days": age,
                "last_observed": last_value,
                "estimated_target_date": add_business_days(
                    origin, step),
                "target_date_note": (
                    "Monday-Friday business-day estimate; Uzbek "
                    "public holidays shift the step-th published "
                    "observation later"),
                "method": method, "method_kind": "benchmark",
                "parameters": bench["parameters"],
                "central": round(central, 6)
                if _finite(central) and not stale and not shifted
                else None,
                "bands": bands if not stale and not shifted else {},
                "status": status,
                "suppression_reasons": suppression_reasons,
                "level_shift": level_shift,
                "training": {
                    "first": periods[0], "last": origin,
                    "observations": len(train),
                    "numeric": len([v for v in train
                                    if _finite(v)]),
                    "fitted_at_origin": origin,
                },
                "backtest": {
                    "mae": row["mae"], "rmse": row["rmse"],
                    "mase": row["mase"], "bias": row["bias"],
                    "n_origins": row["n_origins"],
                    "past_errors_used": len(errors),
                    "selection_reason":
                        selection["selection_reason"],
                    "champion_benchmark":
                        selection["champion_benchmark"],
                    "best_advanced": selection["best_advanced"],
                },
                "input_sha256": _input_hash(periods, values),
                "label": "model_projection_not_official",
            })
    unavailable = []
    for target in feasibility.get("targets", []):
        decisions = {label: row["decision"] for label, row in
                     target["decisions"].items()}
        if target["role"] in ("structural_liquidity_daily",
                              "provision") or \
                target["frequency"] == "quarterly":
            unavailable.append({
                "id": target["id"], "role": target["role"],
                "frequency": target["frequency"],
                "decisions": decisions,
                "status": "unavailable_no_go",
                "reason": ("not published: coverage/blank-provision "
                           "or sample too short; never "
                           "zero-filled")})
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:forecast_publication",
        "classification": CLASSIFICATION,
        "disclaimer": DISCLAIMER,
        "asof": asof,
        "suppression": SUPPRESSION,
        "forecasts": forecasts,
        "suppressed_research_only": suppressed,
        "unavailable": unavailable,
        "published_forecast": "model_projection_eligible_cells_only",
    }
    result["summary"] = {
        "published": sum(1 for f in forecasts
                         if f["status"] == "published"),
        "suppressed": sum(1 for f in forecasts
                          if f["status"] != "published")
        + len(suppressed),
        "research_only_suppressed": len(suppressed),
        "suppressed_level_shift": sum(
            1 for f in forecasts
            if f["status"] == "suppressed_level_shift"),
        "unavailable_no_go": len(unavailable),
        "targets": sorted({f["id"] for f in forecasts}),
        "horizons": sorted({f["horizon"] for f in forecasts}),
        "origin": max((f["origin"] for f in forecasts),
                      default=None),
        "classification": CLASSIFICATION,
    }
    return result


def summary(publication):
    return publication["summary"]


def validate_publication(publication, data, research, feasibility,
                         backtest, previous=None):
    if publication.get("schema") != SCHEMA:
        raise ValueError("Forecast publication schema mismatch")
    if publication.get("classification") != CLASSIFICATION:
        raise ValueError("Projection must not claim official status")
    if "not an official" not in publication.get("disclaimer", ""):
        raise ValueError("Publication disclaimer missing")
    rebuilt = build_publication(data, research, feasibility, backtest)
    if publication != rebuilt:
        raise ValueError("Publication does not recompute from snapshot")
    eligible = {(t["id"], label)
                for t in backtest["targets"]
                for label, s in t["selections"].items()
                if s["eligibility"] == "eligible_for_b26"}
    for forecast in publication["forecasts"]:
        if (forecast["id"], forecast["horizon"]) not in eligible:
            raise ValueError("Ineligible cell published")
        if forecast["status"] == "published":
            if forecast["central"] is None or \
                    set(forecast["bands"]) != {"50", "80", "95"}:
                raise ValueError("Published cell without bands")
            lows = [forecast["bands"][k]["low"]
                    for k in ("95", "80", "50")]
            highs = [forecast["bands"][k]["high"]
                     for k in ("50", "80", "95")]
            if lows != sorted(lows) or highs != sorted(highs):
                raise ValueError("Bands not nested")
        if forecast["status"] == "suppressed_level_shift":
            if forecast["central"] is not None or forecast["bands"] \
                    or "level_shift_from_last_observation" not in \
                    forecast.get("suppression_reasons", []):
                raise ValueError(
                    "Level-shift cell must publish no central/bands")
    if previous:
        old = {(f["id"], f["horizon"])
               for f in previous.get("forecasts", [])}
        new = {(f["id"], f["horizon"])
               for f in publication["forecasts"]}
        if not old <= new:
            raise ValueError("Forecast coverage regressed")
    return True
