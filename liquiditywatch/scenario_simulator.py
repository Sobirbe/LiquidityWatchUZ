"""Scenario simulator (B27): accounting simulation, not prediction.

The simulator applies user-chosen shocks to the latest certified
structural-liquidity identity ``L = C - R + A - P``.  It is an
accounting exercise: autonomous injections (fiscal/TSA spending
from CBU accounts, CBU FX/gold purchases) raise correspondent
balances and L one-for-one; cash in circulation drains them;
absorption and provision operations only reshuffle between
``C - R`` and ``A - P`` and leave L unchanged by construction.
Reserve-requirement changes need a reservable base, which is not
in the verified snapshot: the base is a labelled user assumption
and the formula is shown, never silently invented.  Policy-rate
effects on UZONIA use a user-assumed pass-through coefficient;
nothing here is an econometric estimate or a causal claim.
"""
import math

SCHEMA = 1
CLASSIFICATION = "accounting_simulation_not_prediction"
DISCLAIMER = (
    "Accounting simulation only: not an econometric prediction, "
    "not an official forecast and not a causal estimate. "
    "Absorption/provision reshuffle liquidity between excess "
    "balances and net operations and leave structural liquidity "
    "unchanged; autonomous fiscal/FX/gold/cash shocks move it "
    "one-for-one by identity. Reserve-base and UZONIA "
    "pass-through inputs are labelled user assumptions.")
BOUNDS = {
    "fiscal_tsa_tn": [-200, 200],
    "cash_change_tn": [-200, 200],
    "fx_gold_tn": [-200, 200],
    "absorption_change_tn": [-200, 200],
    "provision_change_tn": [-200, 200],
    "reserve_ratio_nc_percent": [0, 50],
    "reserve_ratio_fx_percent": [0, 50],
    "assumed_base_nc_tn": [0, 5000],
    "assumed_base_fx_tn": [0, 5000],
    "averaging_ratio": [0, 1],
    "policy_rate_percent": [0, 50],
    "passthrough": [0, 1.5],
    "spread_shift_pp": [-5, 5],
}
DEFAULT_INPUTS = {
    "fiscal_tsa_tn": 0.0, "cash_change_tn": 0.0, "fx_gold_tn": 0.0,
    "absorption_change_tn": 0.0, "provision_change_tn": 0.0,
    "assumed_base_nc_tn": 0.0, "assumed_base_fx_tn": 0.0,
    "passthrough": 0.8, "spread_shift_pp": 0.0,
}
PRESETS = [
    {"id": "baseline", "inputs": {}},
    {"id": "fiscal_injection_10tn",
     "inputs": {"fiscal_tsa_tn": 10.0}},
    {"id": "cash_drain_5tn", "inputs": {"cash_change_tn": 5.0}},
    {"id": "fx_gold_purchase_10tn",
     "inputs": {"fx_gold_tn": 10.0}},
    {"id": "absorption_10tn_reshuffle",
     "inputs": {"absorption_change_tn": 10.0}},
    {"id": "provision_10tn_reshuffle",
     "inputs": {"provision_change_tn": 10.0}},
    {"id": "reserve_tightening_assumed_base",
     "inputs": {"reserve_ratio_nc_percent": 5.0,
                "assumed_base_nc_tn": 400.0}},
    {"id": "policy_plus_1pp_assumed_passthrough",
     "inputs": {"policy_rate_percent": None, "passthrough": 0.8}},
]


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def _series_value(data, key, day):
    for period, value in data.get("series", {}).get(key, {}) \
            .get("points", []):
        if period == day:
            return value
    return None


def _latest_factor(data, factor_id):
    for factor in (data.get("autonomous_factors") or {}) \
            .get("factors", []):
        if factor["id"] == factor_id and factor.get("latest"):
            return factor["latest"]["value"]
    return None


def baseline_from_snapshot(data):
    """Latest certified identity components (trillion UZS)."""
    structural = data.get("structural_liquidity") or {}
    latest = structural.get("latest_available") or {}
    day = latest.get("date")
    if not day:
        return None
    correspondent = _series_value(
        data, "aggregate_liquidity/daily:correspondent", day)
    deviation = _series_value(
        data, "aggregate_liquidity/daily:reserve_deviation", day)
    absorption = _series_value(
        data, "aggregate_liquidity/daily:absorption", day)
    provision = _series_value(
        data, "aggregate_liquidity/daily:provision", day)
    if None in (correspondent, deviation, absorption, provision):
        return None
    policy = None
    for start, end, value in data.get("policy", {}) \
            .get("intervals", []):
        if start <= day <= end:
            policy = value
    uzonia_points = [p for p in data.get("series", {})
                     .get("uzonia/daily:rate", {}).get("points", [])
                     if _finite(p[1])]
    baseline = {
        "date": day,
        "C_tn": correspondent / 1000,
        "R_tn": (correspondent - deviation) / 1000,
        "A_tn": absorption / 1000,
        "P_tn": provision / 1000,
        "policy_rate_percent": policy,
        "reserve_ratio_nc_percent": _latest_factor(
            data, "reserve_ratio_national_currency"),
        "reserve_ratio_fx_percent": _latest_factor(
            data, "reserve_ratio_foreign_currency"),
        "averaging_ratio": _latest_factor(
            data, "reserve_averaging_ratio"),
        "uzonia_percent": uzonia_points[-1][1]
        if uzonia_points else None,
        "uzonia_date": uzonia_points[-1][0] if uzonia_points else None,
        "reserve_base": "unavailable_user_assumption_required",
    }
    baseline["L_tn"] = (baseline["C_tn"] - baseline["R_tn"]
                        + baseline["A_tn"] - baseline["P_tn"])
    return baseline


def simulate(baseline, inputs):
    """Apply shocks; returns components, waterfall and flags."""
    merged = dict(DEFAULT_INPUTS)
    merged.update({
        "reserve_ratio_nc_percent":
            baseline["reserve_ratio_nc_percent"],
        "reserve_ratio_fx_percent":
            baseline["reserve_ratio_fx_percent"],
        "averaging_ratio": baseline["averaging_ratio"],
        "policy_rate_percent": baseline["policy_rate_percent"],
    })
    for key, value in (inputs or {}).items():
        if value is not None:
            merged[key] = value
    errors = []
    for key, (low, high) in BOUNDS.items():
        value = merged.get(key)
        if not _finite(value) or not low <= value <= high:
            errors.append(f"{key}_out_of_bounds")
    if errors:
        return {"status": "invalid_inputs", "errors": errors,
                "inputs": merged}
    fiscal = merged["fiscal_tsa_tn"]
    cash = merged["cash_change_tn"]
    fx_gold = merged["fx_gold_tn"]
    absorption_change = merged["absorption_change_tn"]
    provision_change = merged["provision_change_tn"]
    # Reserve requirement change on labelled assumed bases.
    ratio_changed = (
        merged["reserve_ratio_nc_percent"]
        != baseline["reserve_ratio_nc_percent"]
        or merged["reserve_ratio_fx_percent"]
        != baseline["reserve_ratio_fx_percent"]
        or merged["averaging_ratio"] != baseline["averaging_ratio"])
    base_missing = (
        (merged["reserve_ratio_nc_percent"]
         != baseline["reserve_ratio_nc_percent"]
         and merged["assumed_base_nc_tn"] <= 0)
        or (merged["reserve_ratio_fx_percent"]
            != baseline["reserve_ratio_fx_percent"]
            and merged["assumed_base_fx_tn"] <= 0))
    if ratio_changed and not base_missing:
        required_old = baseline["averaging_ratio"] * (
            merged["assumed_base_nc_tn"]
            * baseline["reserve_ratio_nc_percent"]
            + merged["assumed_base_fx_tn"]
            * baseline["reserve_ratio_fx_percent"]) / 100
        required_new = merged["averaging_ratio"] * (
            merged["assumed_base_nc_tn"]
            * merged["reserve_ratio_nc_percent"]
            + merged["assumed_base_fx_tn"]
            * merged["reserve_ratio_fx_percent"]) / 100
        delta_r = required_new - required_old
    else:
        delta_r = 0.0
    correspondent = (baseline["C_tn"] + fiscal - cash + fx_gold
                     - absorption_change + provision_change)
    reserve = baseline["R_tn"] + delta_r
    absorption = baseline["A_tn"] + absorption_change
    provision = baseline["P_tn"] + provision_change
    liquidity = correspondent - reserve + absorption - provision
    flags = []
    if base_missing:
        flags.append("reserve_base_assumption_missing_delta_r_"
                     "excluded")
    if correspondent < 0:
        flags.append("negative_correspondent_infeasible")
    if absorption < 0:
        flags.append("negative_absorption_infeasible")
    if provision < 0:
        flags.append("negative_provision_infeasible")
    if reserve < 0:
        flags.append("negative_reserve_requirement_infeasible")
    uzonia = None
    if baseline["uzonia_percent"] is not None and \
            baseline["policy_rate_percent"] is not None:
        uzonia = (baseline["uzonia_percent"]
                  + merged["passthrough"]
                  * (merged["policy_rate_percent"]
                     - baseline["policy_rate_percent"])
                  + merged["spread_shift_pp"])
    waterfall = [
        {"step": "baseline_L", "delta_tn": baseline["L_tn"],
         "kind": "total"},
        {"step": "fiscal_tsa", "delta_tn": fiscal,
         "kind": "autonomous"},
        {"step": "cash", "delta_tn": -cash, "kind": "autonomous"},
        {"step": "fx_gold", "delta_tn": fx_gold,
         "kind": "autonomous"},
        {"step": "reserve_requirement", "delta_tn": -delta_r,
         "kind": "parameter_assumed_base"},
        {"step": "absorption_reshuffle", "delta_tn": 0.0,
         "kind": "reshuffle_net_zero",
         "gross_tn": absorption_change},
        {"step": "provision_reshuffle", "delta_tn": 0.0,
         "kind": "reshuffle_net_zero",
         "gross_tn": provision_change},
        {"step": "scenario_L", "delta_tn": liquidity,
         "kind": "total"},
    ]
    return {
        "status": "partial_reserve_base_missing" if base_missing
        else "simulated",
        "inputs": merged,
        "components_tn": {
            "C": round(correspondent, 6), "R": round(reserve, 6),
            "A": round(absorption, 6), "P": round(provision, 6),
            "L": round(liquidity, 6),
            "excess_C_minus_R": round(correspondent - reserve, 6),
            "net_operations_A_minus_P": round(
                absorption - provision, 6),
        },
        "delta_L_tn": round(liquidity - baseline["L_tn"], 6),
        "delta_R_tn": round(delta_r, 6),
        "waterfall": waterfall,
        "uzonia_scenario_percent": round(uzonia, 6)
        if uzonia is not None else None,
        "uzonia_basis": ("user_assumed_passthrough_not_estimated"),
        "flags": flags,
        "label": CLASSIFICATION,
    }


def build_simulator(data):
    baseline = baseline_from_snapshot(data)
    if baseline is None:
        return {
            "schema": SCHEMA, "indicator_id": "derived:scenario_simulator",
            "classification": CLASSIFICATION,
            "disclaimer": DISCLAIMER, "baseline": None,
            "status": "unavailable_no_certified_baseline",
            "presets": [], "summary": {"status": "unavailable",
                                       "presets": 0},
        }
    presets = []
    for preset in PRESETS:
        inputs = dict(preset["inputs"])
        if preset["id"] == "policy_plus_1pp_assumed_passthrough":
            inputs["policy_rate_percent"] = \
                baseline["policy_rate_percent"] + 1.0
        presets.append({"id": preset["id"], "inputs": inputs,
                        "result": simulate(baseline, inputs)})
    result = {
        "schema": SCHEMA,
        "indicator_id": "derived:scenario_simulator",
        "classification": CLASSIFICATION,
        "disclaimer": DISCLAIMER,
        "baseline": baseline,
        "bounds": BOUNDS,
        "default_inputs": DEFAULT_INPUTS,
        "formula": ("L = C - R + A - P; C' = C + fiscal - cash + "
                    "FX/gold - absorption change + provision "
                    "change; delta R from labelled assumed "
                    "reservable bases only"),
        "presets": presets,
        "status": "available",
    }
    result["summary"] = {
        "status": "available",
        "baseline_date": baseline["date"],
        "baseline_L_tn": round(baseline["L_tn"], 6),
        "presets": len(presets),
        "classification": CLASSIFICATION,
    }
    return result


def summary(simulator):
    return simulator["summary"]


def validate_simulator(simulator, data, previous=None):
    if simulator.get("schema") != SCHEMA:
        raise ValueError("Scenario simulator schema mismatch")
    if simulator.get("classification") != CLASSIFICATION:
        raise ValueError("Simulator must stay accounting-only")
    if "not an econometric prediction" not in \
            simulator.get("disclaimer", ""):
        raise ValueError("Simulator disclaimer missing")
    rebuilt = build_simulator(data)
    if simulator != rebuilt:
        raise ValueError("Simulator does not recompute from snapshot")
    for preset in simulator.get("presets", []):
        result = preset["result"]
        steps = {row["step"]: row for row in result["waterfall"]}
        if steps["absorption_reshuffle"]["delta_tn"] != 0.0 or \
                steps["provision_reshuffle"]["delta_tn"] != 0.0:
            raise ValueError("Reshuffle must leave L unchanged")
    return True
