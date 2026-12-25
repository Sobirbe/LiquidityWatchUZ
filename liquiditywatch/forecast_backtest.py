"""Rolling-origin backtesting (B25): models vs benchmarks.

Chronological expanding-window evaluation of the B23 benchmarks and
B24 advanced models for B22 go/conditional targets only.  No random
split, no test-period tuning: every fit uses only observations up to
its origin, order/parameter selection happens inside each training
window, and conformal intervals at an origin use only errors whose
actuals were already known by that origin.  Because no real-time
vintage archive exists, results are pseudo-real-time on final
revised data and are labelled as such -- revised data is never
presented as known at the origin.

Protocol (fixed in advance): origins every 5 daily observations /
every month, minimum train daily 250 / monthly 36, exact B22
horizon steps, missing actuals skipped (blank never zero), advanced
models refit every 8 daily origins (40 observations) / every 3
monthly origins, benchmarks refit every origin.  Monthly
cross-series predictors carry a one-month embargo for bulletin
publication lag; daily predictors are the last published values at
the origin.  The champion benchmark per target/horizon is the
lowest-MAE benchmark on near-full origin coverage.

Selection rule (stated before results): a complex model is selected
only if, on common origins against the champion benchmark, its MAE
ratio is at most 0.97, RMSE ratio at most 1.02, the Diebold-Mariano
p-value is below 0.10 or the block-bootstrap MAE-ratio interval
lies below 1, both sample halves have MAE ratio at most 1.05, and
at least 30 common origins exist.  Otherwise the benchmark is
retained.  No current-origin forecast values are published; B26
decides publication with intervals.
"""
import hashlib
import math
import random

from liquiditywatch.comparisons import catalogue
from liquiditywatch.forecast_benchmarks import (
    METHODS as BENCHMARK_METHODS, benchmark_forecasts)
from liquiditywatch.forecast_feasibility import (
    CRITERIA, HORIZONS, SEASONAL_PERIOD, grid_series)
from liquiditywatch.forecast_models import (
    MODELS, PREDICTORS, VAR_SYSTEMS, aligned_predictors, fit_model,
    predict_model, usable_breaks)

SCHEMA = 1
CLASSIFICATION = "experimental_backtest_no_forecast_published"
DISCLAIMER = (
    "Experimental rolling-origin backtest only: not an official "
    "forecast and no current-origin future values are published. "
    "Evaluation is pseudo-real-time on final revised data because "
    "no vintage archive is stored. Model selection follows the "
    "pre-stated rule against the champion benchmark; publication "
    "with intervals is decided in B26.")
ORIGIN_STRIDE = {"daily": 5, "monthly": 1, "quarterly": 1}
REFIT_EVERY = {"daily": 8, "monthly": 3, "quarterly": 1}
EMBARGO = {"daily": 0, "monthly": 1, "quarterly": 1}
INTERVAL_LEVELS = (50, 80, 95)
MIN_INTERVAL_ERRORS = 30
SELECTION = {
    "mae_ratio_max": 0.97,
    "rmse_ratio_max": 1.02,
    "dm_p_max": 0.10,
    "half_mae_ratio_max": 1.05,
    "min_common_origins": 30,
    "rule": ("complex model selected only if MAE ratio <=0.97 and "
             "RMSE ratio <=1.02 vs champion benchmark on common "
             "origins, DM p<0.10 or bootstrap CI below 1, both "
             "halves MAE ratio <=1.05, n>=30; otherwise benchmark "
             "retained"),
}
BREAK_SPLIT = {"daily": "2025-08-01", "monthly": "2025-04",
               "quarterly": "2025-Q2"}


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def _quantile(sorted_values, probability):
    if not sorted_values:
        return None
    # Finite-sample conformal index.
    index = math.ceil((len(sorted_values) + 1) * probability) - 1
    index = max(0, min(len(sorted_values) - 1, index))
    return sorted_values[index]


def _seasonal_scale(train, period):
    diffs = [abs(train[i] - train[i - period])
             for i in range(period, len(train))
             if _finite(train[i]) and _finite(train[i - period])]
    return sum(diffs) / len(diffs) if diffs else None


def _shift(series, embargo):
    if not embargo:
        return list(series)
    return [None] * embargo + list(series[:-embargo])


def backtest_target(target_id, frequency, periods, values,
                    predictors, breaks, var_cache=None):
    """Rolling-origin records for one target.

    ``predictors`` are aligned to ``periods``; the monthly embargo
    is applied here.  Returns per-method/horizon origin records
    (kept in memory only; the snapshot stores aggregates).
    """
    horizons = HORIZONS[frequency]
    steps = [h["steps"] for h in horizons]
    max_step = max(steps)
    min_train = CRITERIA["min_train"][frequency]
    stride = ORIGIN_STRIDE[frequency]
    refit_every = REFIT_EVERY[frequency]
    embargo = EMBARGO[frequency]
    ardl_ids = [pid for pid in PREDICTORS.get(target_id, ())
                if pid in predictors]
    shifted = {pid: _shift(series, embargo)
               for pid, series in predictors.items()}
    methods = list(BENCHMARK_METHODS) + list(MODELS)
    records = {(method, h["label"]): [] for method in methods
               for h in horizons}
    unavailable = {(method, h["label"]): 0 for method in methods
                   for h in horizons}
    # Past errors by (method, horizon): (known_index, error).
    past_errors = {(method, h["label"]): [] for method in methods
                   for h in horizons}
    fitted = {}
    origins = []
    origin_number = 0
    for origin in range(min_train - 1,
                        len(values) - max_step, stride):
        train = values[:origin + 1]
        numeric_train = [v for v in train if _finite(v)]
        if len(numeric_train) < min_train:
            continue
        origins.append(periods[origin])
        train_periods = periods[:origin + 1]
        train_predictors = {pid: series[:origin + 1]
                            for pid, series in shifted.items()}
        scale = _seasonal_scale(train, SEASONAL_PERIOD[frequency])
        last = numeric_train[-1]
        forecasts = {}
        bench = benchmark_forecasts(train, max_step, frequency)
        for method in BENCHMARK_METHODS:
            forecasts[method] = {
                step: bench[method]["values"][step - 1]
                for step in steps
                if _finite(bench[method]["values"][step - 1])}
        if origin_number % refit_every == 0 or not fitted:
            fitted = {}
            for model in MODELS:
                model_predictors = (
                    {pid: train_predictors[pid] for pid in ardl_ids}
                    if model == "ardl" else train_predictors)
                cache_key = None
                if model == "var" and var_cache is not None and \
                        target_id in VAR_SYSTEMS.get(frequency, ()):
                    cache_key = (frequency, periods[origin])
                    if cache_key in var_cache:
                        fitted[model] = var_cache[cache_key]
                        continue
                fitted[model] = fit_model(
                    model, target_id, frequency, train_periods,
                    train, model_predictors, breaks, steps)
                if cache_key is not None:
                    var_cache[cache_key] = fitted[model]
        for model in MODELS:
            model_predictors = (
                {pid: train_predictors[pid] for pid in ardl_ids}
                if model == "ardl" else train_predictors)
            forecasts[model] = predict_model(
                fitted.get(model), target_id, frequency,
                train_periods, train, model_predictors, breaks,
                steps)
        for horizon in horizons:
            step = horizon["steps"]
            actual = values[origin + step]
            if not _finite(actual):
                continue
            for method in methods:
                key = (method, horizon["label"])
                forecast = forecasts.get(method, {}).get(step)
                if not _finite(forecast):
                    unavailable[key] += 1
                    continue
                error = forecast - actual
                known = sorted(e for known_index, e
                               in past_errors[key]
                               if known_index <= origin)
                intervals = {}
                if len(known) >= MIN_INTERVAL_ERRORS:
                    for level in INTERVAL_LEVELS:
                        tail = (1 - level / 100) / 2
                        low = forecast + _quantile(known, tail)
                        high = forecast + _quantile(known, 1 - tail)
                        intervals[level] = (low, high)
                records[key].append({
                    "origin": periods[origin],
                    "origin_index": origin,
                    "actual": actual, "forecast": forecast,
                    "error": error, "last": last, "scale": scale,
                    "intervals": intervals,
                })
                past_errors[key].append((origin + step, error))
        origin_number += 1
    return {"origins": origins, "records": records,
            "unavailable": unavailable, "methods": methods}


def _metrics(rows):
    if not rows:
        return {"n_origins": 0, "mae": None, "rmse": None,
                "mase": None, "bias": None,
                "directional_accuracy": None, "directional_n": 0,
                "coverage": {}, "mean_width_80": None}
    errors = [r["error"] for r in rows]
    scaled = [abs(r["error"]) / r["scale"] for r in rows
              if r["scale"]]
    directional = [(r["forecast"] - r["last"])
                   * (r["actual"] - r["last"]) > 0
                   for r in rows
                   if r["actual"] != r["last"]
                   and r["forecast"] != r["last"]]
    coverage, widths = {}, []
    for level in INTERVAL_LEVELS:
        covered = [r["intervals"][level][0] <= r["actual"]
                   <= r["intervals"][level][1]
                   for r in rows if level in r["intervals"]]
        coverage[str(level)] = {
            "n": len(covered),
            "coverage": round(sum(covered) / len(covered), 6)
            if covered else None}
        if level == 80:
            widths = [r["intervals"][80][1] - r["intervals"][80][0]
                      for r in rows if 80 in r["intervals"]]
    return {
        "n_origins": len(rows),
        "mae": round(sum(abs(e) for e in errors) / len(errors), 6),
        "rmse": round(math.sqrt(
            sum(e * e for e in errors) / len(errors)), 6),
        "mase": round(sum(scaled) / len(scaled), 6) if scaled
        else None,
        "bias": round(sum(errors) / len(errors), 6),
        "directional_accuracy": round(
            sum(directional) / len(directional), 6)
        if directional else None,
        "directional_n": len(directional),
        "coverage": coverage,
        "mean_width_80": round(sum(widths) / len(widths), 6)
        if widths else None,
    }


def _dm_test(loss_diff, step, stride):
    """Diebold-Mariano with Newey-West HAC; normal approximation."""
    n = len(loss_diff)
    if n < 20:
        return None
    mean = sum(loss_diff) / n
    lag = max(0, min(n - 1, math.ceil(step / stride) - 1))
    variance = sum((d - mean) ** 2 for d in loss_diff) / n
    for k in range(1, lag + 1):
        weight = 1 - k / (lag + 1)
        cov = sum((loss_diff[i] - mean)
                  * (loss_diff[i - k] - mean)
                  for i in range(k, n)) / n
        variance += 2 * weight * cov
    if variance <= 0:
        return None
    statistic = mean / math.sqrt(variance / n)
    p_value = 1 - math.erf(abs(statistic) / math.sqrt(2))
    return {"statistic": round(statistic, 4),
            "p_value": round(p_value, 6), "hac_lag": lag, "n": n}


def _bootstrap_ratio(model_errors, champion_errors, step, stride,
                     seed_text, reps=500):
    n = len(model_errors)
    if n < 30:
        return None
    block = max(2, math.ceil(step / stride))
    seed = int(hashlib.sha256(seed_text.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    ratios = []
    model_abs = [abs(e) for e in model_errors]
    champ_abs = [abs(e) for e in champion_errors]
    for _ in range(reps):
        indices = []
        while len(indices) < n:
            start = rng.randrange(n)
            indices.extend((start + i) % n for i in range(block))
        indices = indices[:n]
        champ = sum(champ_abs[i] for i in indices)
        if champ > 0:
            ratios.append(
                sum(model_abs[i] for i in indices) / champ)
    if len(ratios) < reps // 2:
        return None
    ratios.sort()
    return {"block_length": block, "reps": len(ratios),
            "ci_90": [round(ratios[int(0.05 * len(ratios))], 6),
                      round(ratios[int(0.95 * len(ratios)) - 1],
                            6)]}


def _pairwise(model_rows, champion_rows, step, stride):
    champion = {r["origin_index"]: r for r in champion_rows}
    pairs = [(r, champion[r["origin_index"]]) for r in model_rows
             if r["origin_index"] in champion]
    if not pairs:
        return {"n_common": 0}
    model_mae = sum(abs(m["error"]) for m, _ in pairs) / len(pairs)
    champ_mae = sum(abs(c["error"]) for _, c in pairs) / len(pairs)
    model_rmse = math.sqrt(
        sum(m["error"] ** 2 for m, _ in pairs) / len(pairs))
    champ_rmse = math.sqrt(
        sum(c["error"] ** 2 for _, c in pairs) / len(pairs))
    half = len(pairs) // 2
    halves = []
    for part in (pairs[:half], pairs[half:]):
        if part:
            denom = sum(abs(c["error"]) for _, c in part)
            halves.append(round(
                sum(abs(m["error"]) for m, _ in part) / denom, 6)
                if denom else None)
    loss_diff = [abs(m["error"]) - abs(c["error"]) for m, c in pairs]
    return {
        "n_common": len(pairs),
        "mae_ratio": round(model_mae / champ_mae, 6)
        if champ_mae else None,
        "rmse_ratio": round(model_rmse / champ_rmse, 6)
        if champ_rmse else None,
        "half_mae_ratios": halves,
        "dm": _dm_test(loss_diff, step, stride),
        "_pairs": pairs,
    }


def _selection(pairwise, bootstrap):
    if pairwise.get("n_common", 0) < SELECTION["min_common_origins"]:
        return False, "insufficient_common_origins"
    if pairwise["mae_ratio"] is None or \
            pairwise["mae_ratio"] > SELECTION["mae_ratio_max"]:
        return False, "mae_improvement_below_3pct"
    if pairwise["rmse_ratio"] is None or \
            pairwise["rmse_ratio"] > SELECTION["rmse_ratio_max"]:
        return False, "rmse_worse_than_tolerance"
    dm = pairwise.get("dm") or {}
    bootstrap_ok = bool(bootstrap
                        and bootstrap["ci_90"][1] < 1.0)
    if not (dm.get("p_value", 1) < SELECTION["dm_p_max"]
            or bootstrap_ok):
        return False, "improvement_not_statistically_supported"
    halves = pairwise.get("half_mae_ratios") or []
    if len(halves) != 2 or any(
            h is None or h > SELECTION["half_mae_ratio_max"]
            for h in halves):
        return False, "unstable_across_halves"
    return True, "passes_pre_stated_selection_rule"


def summarise_target(target, result):
    frequency = target["frequency"]
    stride = ORIGIN_STRIDE[frequency]
    rows, selections = [], {}
    for horizon in HORIZONS[frequency]:
        label, step = horizon["label"], horizon["steps"]
        metrics = {}
        for method in result["methods"]:
            key = (method, label)
            metrics[method] = _metrics(result["records"][key])
            metrics[method]["unavailable_origins"] = \
                result["unavailable"][key]
        bench = {m: metrics[m] for m in BENCHMARK_METHODS
                 if metrics[m]["mae"] is not None}
        champion = None
        if bench:
            full = max(m["n_origins"] for m in bench.values())
            eligible = {m: v for m, v in bench.items()
                        if v["n_origins"] >= 0.9 * full}
            champion = min(eligible, key=lambda m: eligible[m]["mae"])
        advanced = {m: metrics[m] for m in MODELS
                    if metrics[m]["mae"] is not None}
        best_advanced = None
        if advanced:
            full = max(m["n_origins"] for m in advanced.values())
            eligible = {m: v for m, v in advanced.items()
                        if v["n_origins"] >= 0.9 * full}
            if eligible:
                best_advanced = min(
                    eligible, key=lambda m: eligible[m]["mae"])
        pairwise = {}
        bootstrap = None
        if champion:
            for model in MODELS:
                pair = _pairwise(
                    result["records"][(model, label)],
                    result["records"][(champion, label)],
                    step, stride)
                pairs = pair.pop("_pairs", [])
                if model == best_advanced and pairs:
                    bootstrap = _bootstrap_ratio(
                        [m["error"] for m, _ in pairs],
                        [c["error"] for _, c in pairs],
                        step, stride,
                        f"{target['id']}|{label}|{model}|{champion}")
                    pair["bootstrap_mae_ratio"] = bootstrap
                # Break split stability for the best advanced model.
                if model == best_advanced and pairs:
                    split = BREAK_SPLIT[frequency]
                    sides = []
                    for part in ([p for p in pairs
                                  if p[0]["origin"] < split],
                                 [p for p in pairs
                                  if p[0]["origin"] >= split]):
                        if len(part) >= 15:
                            denom = sum(abs(c["error"])
                                        for _, c in part)
                            sides.append(round(
                                sum(abs(m["error"]) for m, _ in part)
                                / denom, 6) if denom else None)
                        else:
                            sides.append(None)
                    pair["break_split"] = {
                        "split": split, "mae_ratios": sides}
                pairwise[model] = pair
        selected, reason = (False, "no_champion_benchmark")
        if champion and best_advanced:
            selected, reason = _selection(
                pairwise[best_advanced], bootstrap)
        decision = target["decisions"].get(label)
        chosen = best_advanced if selected else champion
        coverage80 = (metrics[chosen]["coverage"].get("80", {})
                      if chosen else {})
        interval_ok = (
            coverage80.get("n", 0) >= 20
            and coverage80.get("coverage") is not None
            and 0.65 <= coverage80["coverage"] <= 0.95)
        if decision == "go_research" and chosen and interval_ok:
            eligibility = "eligible_for_b26"
        elif decision == "conditional_research":
            eligibility = "research_only_conditional"
        else:
            eligibility = "not_eligible"
        selections[label] = {
            "decision": decision,
            "champion_benchmark": champion,
            "best_advanced": best_advanced,
            "complex_model_selected": selected,
            "selection_reason": reason,
            "chosen_method": chosen,
            "chosen_kind": ("advanced_model" if selected
                            else "benchmark"),
            "interval_80_ok": interval_ok,
            "eligibility": eligibility,
        }
        for method in result["methods"]:
            row = {"method": method,
                   "kind": ("benchmark"
                            if method in BENCHMARK_METHODS
                            else "advanced_model"),
                   "horizon": label, "steps": step,
                   **metrics[method]}
            if method in pairwise:
                row["vs_champion"] = pairwise[method]
            rows.append(row)
    return rows, selections


def build_backtest(data, research, feasibility):
    entries = {e["id"]: e for e in catalogue(data, research)}
    targets, excluded = [], []
    var_cache = {}
    for target in feasibility.get("targets", []):
        decisions = {label: row["decision"] for label, row in
                     target["decisions"].items()}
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
        periods = [p for p, _ in grid]
        values = [v for _, v in grid]
        predictor_ids = list(PREDICTORS.get(target["id"], ()))
        for pid in VAR_SYSTEMS.get(target["frequency"], ()):
            if pid != target["id"] and pid not in predictor_ids:
                predictor_ids.append(pid)
        predictors = aligned_predictors(
            data, research, entries, target["id"], periods,
            predictor_ids)
        breaks = usable_breaks(data, target["id"])
        result = backtest_target(
            target["id"], target["frequency"], periods, values,
            predictors, breaks, var_cache)
        target_view = {**target, "decisions": decisions}
        rows, selections = summarise_target(target_view, result)
        targets.append({
            "id": target["id"], "names": target["names"],
            "role": target["role"], "frequency": target["frequency"],
            "unit": target["unit"], "decisions": decisions,
            "origins": len(result["origins"]),
            "first_origin": result["origins"][0]
            if result["origins"] else None,
            "last_origin": result["origins"][-1]
            if result["origins"] else None,
            "rows": rows, "selections": selections,
        })
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:forecast_backtest",
        "classification": CLASSIFICATION,
        "disclaimer": DISCLAIMER,
        "protocol": {
            "window": "expanding, chronological, no random split",
            "min_train": CRITERIA["min_train"],
            "origin_stride": ORIGIN_STRIDE,
            "refit_every_origins": REFIT_EVERY,
            "predictor_embargo_periods": EMBARGO,
            "horizons": HORIZONS,
            "intervals": ("conformal from past errors known by the "
                          "origin only, levels 50/80/95, minimum "
                          f"{MIN_INTERVAL_ERRORS} past errors"),
            "vintages": ("pseudo-real-time on final revised data; "
                         "no vintage archive stored"),
            "champion_benchmark": ("lowest-MAE benchmark on "
                                   "near-full origin coverage; "
                                   "multiplicity caveat applies"),
        },
        "selection_rule": SELECTION,
        "targets": targets,
        "excluded": excluded,
        "current_origin_forecast_values": "not_published",
        "published_forecast": "unavailable_no_go_until_b26",
    }
    selections = [s for t in targets
                  for s in t["selections"].values()]
    result["summary"] = {
        "targets_evaluated": len(targets),
        "targets_excluded": len(excluded),
        "methods": list(BENCHMARK_METHODS) + list(MODELS),
        "backtest_rows": sum(len(t["rows"]) for t in targets),
        "complex_models_selected": sum(
            1 for s in selections if s["complex_model_selected"]),
        "benchmarks_retained": sum(
            1 for s in selections
            if not s["complex_model_selected"]),
        "eligible_for_b26": sum(
            1 for s in selections
            if s["eligibility"] == "eligible_for_b26"),
        "current_origin_forecast_values": "not_published",
        "published_forecast": result["published_forecast"],
    }
    return result


def summary(backtest):
    return backtest["summary"]


def validate_backtest(backtest, data, research, feasibility,
                      previous=None):
    if backtest.get("schema") != SCHEMA:
        raise ValueError("Forecast backtest schema mismatch")
    if backtest.get("classification") != CLASSIFICATION:
        raise ValueError("Backtest must stay experimental")
    if "no current-origin future values are published" not in \
            backtest.get("disclaimer", ""):
        raise ValueError("Backtest disclaimer missing")
    if backtest.get("current_origin_forecast_values") != \
            "not_published":
        raise ValueError("Current-origin forecast values published")
    rebuilt = build_backtest(data, research, feasibility)
    if backtest != rebuilt:
        raise ValueError("Backtest does not recompute from snapshot")
    for target in backtest["targets"]:
        if not any(d in ("go_research", "conditional_research")
                   for d in target["decisions"].values()):
            raise ValueError(f"No-go target backtested: {target['id']}")
        for selection in target["selections"].values():
            if selection["eligibility"] == "eligible_for_b26" and \
                    selection["decision"] != "go_research":
                raise ValueError("Conditional target eligible for B26")
    if previous:
        old_ids = {t["id"] for t in previous.get("targets", [])}
        new_ids = {t["id"] for t in backtest["targets"]}
        if not old_ids <= new_ids:
            raise ValueError("Backtest target coverage regressed")
    return True
