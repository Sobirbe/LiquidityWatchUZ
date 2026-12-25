"""Automated forecast operations (B28): vintages and monitoring.

Every release refreshes the B26 projection through the existing
release route (no workflow change): benchmarks refit at each new
origin, the B25 selection rule reruns in full, and a complex model
can replace a benchmark only by passing that pre-stated rule --
never by default.  Each published vintage is archived append-only
in the snapshot with a content hash; older vintages are marked
superseded, never edited or deleted (bounded to the most recent
``MAX_VINTAGES`` with the truncation recorded).

Realised-error monitoring matches matured vintages to the actual
step-th published observation after their origin and tracks error,
band coverage and degradation per target/horizon.  Pre-stated
degradation rules: over the last 20 matured vintages of a cell,
80% coverage below 50% or MAE above twice the B25 backtest MAE
marks the cell degraded and recommends suppression until the
backtest revalidates it.  Failure recovery keeps the
last-known-good vintage visible as stale/suppressed -- it is
never silently republished as current, and empty or failed
forecasts never replace a verified release (release validation
fails first).
"""
import hashlib
import json
import math
from datetime import date

from liquiditywatch.comparisons import catalogue
from liquiditywatch.forecast_feasibility import grid_series

SCHEMA = 1
CLASSIFICATION = "forecast_operations_monitoring"
DISCLAIMER = (
    "Forecast operations record: append-only projection vintages, "
    "realised-error monitoring and degradation rules. Projections "
    "remain LiquidityWatch model projections, not official "
    "statistics. A stale or degraded vintage is suppressed, never "
    "republished as current.")
MAX_VINTAGES = 365
DEGRADATION = {
    "window_matured_vintages": 20,
    "min_matured_for_verdict": 10,
    "coverage_80_floor": 0.50,
    "mae_multiple_of_backtest": 2.0,
    "rule": ("cell degraded if, over the last 20 matured "
             "vintages (min 10 for a verdict), realised 80% "
             "coverage <50% or realised MAE >2x B25 backtest MAE; "
             "degraded cells are recommended for suppression "
             "until backtest revalidation"),
}
SCHEDULE = {
    "refresh": "every release build (existing weekday release route)",
    "benchmark_refit": "each new origin",
    "selection_rerun": ("full B25 rolling-origin backtest each "
                        "release; complex model replaces benchmark "
                        "only via the pre-stated selection rule"),
    "workflow_change": ("none; no workflow files edited. A "
                        "separate forecast schedule would need a "
                        "workflow change by the repository owner"),
    "failure_recovery": ("build/validation failure keeps the "
                         "verified last-known-good release; stale "
                         "or degraded vintages are labelled "
                         "suppressed, never shown as current"),
}


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def vintage_of(publication):
    cells = [{
        "id": f["id"], "horizon": f["horizon"], "steps": f["steps"],
        "origin": f["origin"],
        "estimated_target_date": f["estimated_target_date"],
        "method": f["method"], "central": f["central"],
        "bands": {level: [band["low"], band["high"]]
                  for level, band in f["bands"].items()},
        "status": f["status"],
        "backtest_mae": f["backtest"]["mae"],
        "input_sha256": f["input_sha256"],
    } for f in publication.get("forecasts", [])]
    payload = json.dumps(
        {"asof": publication.get("asof"), "cells": cells},
        sort_keys=True, separators=(",", ":")).encode()
    return {
        "vintage_id": "fc-" + hashlib.sha256(payload).hexdigest()[:16],
        "asof": publication.get("asof"),
        "origin": publication["summary"].get("origin"),
        "cells": cells,
        "status": "current",
    }


def _actual_at_step(data, research, entries, target_id, origin,
                    steps):
    entry = entries.get(target_id)
    if entry is None:
        return None, None
    grid = [(p, v) for p, v in grid_series(data, research, entry)
            if _finite(v)]
    periods = [p for p, _ in grid]
    if origin not in periods:
        return None, None
    index = periods.index(origin) + steps
    if index >= len(grid):
        return None, None
    return grid[index]


def monitor_vintages(data, research, vintages):
    entries = {e["id"]: e for e in catalogue(data, research)}
    matured = []
    for vintage in vintages:
        for cell in vintage["cells"]:
            if cell["status"] != "published" or \
                    cell["central"] is None:
                continue
            actual_date, actual = _actual_at_step(
                data, research, entries, cell["id"],
                cell["origin"], cell["steps"])
            if actual is None:
                continue
            covered = {}
            for level, (low, high) in cell["bands"].items():
                covered[level] = low <= actual <= high
            matured.append({
                "vintage_id": vintage["vintage_id"],
                "id": cell["id"], "horizon": cell["horizon"],
                "origin": cell["origin"],
                "actual_date": actual_date, "actual": actual,
                "central": cell["central"],
                "error": round(cell["central"] - actual, 6),
                "covered": covered,
                "backtest_mae": cell["backtest_mae"],
            })
    cells = {}
    for row in matured:
        cells.setdefault((row["id"], row["horizon"]), []).append(row)
    verdicts = []
    for (target_id, horizon), rows in sorted(cells.items()):
        window = rows[-DEGRADATION["window_matured_vintages"]:]
        mae = sum(abs(r["error"]) for r in window) / len(window)
        covered80 = [r["covered"].get("80") for r in window
                     if r["covered"].get("80") is not None]
        coverage80 = (sum(covered80) / len(covered80)
                      if covered80 else None)
        backtest_mae = window[-1]["backtest_mae"]
        if len(window) < DEGRADATION["min_matured_for_verdict"]:
            verdict = "insufficient_matured_vintages"
        elif (coverage80 is not None and coverage80
              < DEGRADATION["coverage_80_floor"]) or (
                backtest_mae and mae > DEGRADATION
                ["mae_multiple_of_backtest"] * backtest_mae):
            verdict = "degraded_suppress_recommended"
        else:
            verdict = "healthy"
        verdicts.append({
            "id": target_id, "horizon": horizon,
            "matured": len(rows), "window": len(window),
            "realised_mae": round(mae, 6),
            "realised_coverage_80": round(coverage80, 6)
            if coverage80 is not None else None,
            "backtest_mae": backtest_mae,
            "verdict": verdict,
        })
    return {"matured": matured, "verdicts": verdicts}


def build_operations(data, research, publication, previous=None):
    current = vintage_of(publication)
    vintages = []
    truncated = 0
    for vintage in (previous or {}).get("vintages", []):
        if vintage["vintage_id"] == current["vintage_id"]:
            continue
        vintages.append({**vintage, "status": "superseded"})
    vintages.append(current)
    if len(vintages) > MAX_VINTAGES:
        truncated = len(vintages) - MAX_VINTAGES
        vintages = vintages[-MAX_VINTAGES:]
    monitoring = monitor_vintages(data, research, vintages)
    degraded = [v for v in monitoring["verdicts"]
                if v["verdict"] == "degraded_suppress_recommended"]
    published = publication["summary"]["published"]
    state = ("degraded_cells_present" if degraded else
             "published" if published else
             "suppressed_no_eligible_cells")
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:forecast_operations",
        "classification": CLASSIFICATION,
        "disclaimer": DISCLAIMER,
        "schedule": SCHEDULE,
        "degradation": DEGRADATION,
        "state": state,
        "current_vintage_id": current["vintage_id"],
        "vintages": vintages,
        "vintages_truncated": truncated,
        "monitoring": monitoring,
        "last_known_good": {
            "vintage_id": current["vintage_id"]
            if published else (vintages[-2]["vintage_id"]
                               if len(vintages) > 1 else None),
            "policy": ("retained and labelled stale/suppressed on "
                       "failure; never republished as current"),
        },
    }
    result["summary"] = {
        "state": state,
        "vintages": len(vintages),
        "current_vintage_id": current["vintage_id"],
        "matured_cells": len(monitoring["matured"]),
        "degraded_cells": len(degraded),
        "published_cells": published,
        "classification": CLASSIFICATION,
    }
    return result


def summary(operations):
    return operations["summary"]


def validate_operations(operations, data, research, publication,
                        previous=None):
    if operations.get("schema") != SCHEMA:
        raise ValueError("Forecast operations schema mismatch")
    if operations.get("classification") != CLASSIFICATION:
        raise ValueError("Operations classification mismatch")
    if "never republished as current" not in \
            operations.get("disclaimer", ""):
        raise ValueError("Operations disclaimer missing")
    rebuilt = build_operations(data, research, publication, previous)
    if operations != rebuilt:
        raise ValueError("Operations do not recompute from snapshot")
    ids = [v["vintage_id"] for v in operations["vintages"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate forecast vintage")
    if operations["vintages"] and \
            operations["vintages"][-1]["status"] != "current":
        raise ValueError("Latest vintage must be current")
    if previous:
        old_ids = {v["vintage_id"]
                   for v in previous.get("vintages", [])}
        if not old_ids <= set(ids) and \
                operations["vintages_truncated"] == 0:
            raise ValueError("Vintage archive regressed")
    return True
