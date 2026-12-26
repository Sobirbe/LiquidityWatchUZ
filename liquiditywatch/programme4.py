"""Programme 4.0 remediation artefacts.

One recompute-validated snapshot section carrying: the 96-indicator audit,
monthly-coverage/CBUSS source states, structural-liquidity diagnostics
(turnover discrepancy, duplicate rows, decomposition layers), a prospective
observation-vintage archive, forecast-performance rows with separated
evaluation bases, and monetary-intelligence derived indicators.

Integrity rules inherited from B01-B34: blank provision is never zero,
unavailable indicators stay unavailable with the missing input named,
cumulative flows are never reconciled against average-stock changes, and
no composite score is constructed.
"""
import hashlib
import json
from datetime import date

REFRESH_MECHANISMS = {
    "daily_export": "weekday release build (full-history CBU export re-import)",
    "bulletin_workbook": "weekday release: dynamic bulletin discovery; rebuild on new/revised edition",
    "bulletin_pdf": "weekday release: historical bulletin reconciliation",
    "liquidity_review_pdf": "weekday release: quarterly review discovery/extraction",
    "policy_workbook": "weekday release: policy workbook discovery",
    "concentration_csv": "reviewed CSV in repository; cross-checked against quarterly reviews each release",
    "research_input": "pinned reviewed snapshot; manual versioned update only",
    "derived": "recalculated each release from verified inputs",
    "autonomous_factor": "recalculated each release from reviews/workbook/reserve page",
}
RELEVANCE = {
    "published": "official input series",
    "autonomous_factor": "liquidity driver accounting",
    "derived": "independent analytical value beyond official tables",
    "research_input": "secondary research context",
}


def _points(data, key):
    return data.get("series", {}).get(key, {}).get("points", [])


def _numeric(points):
    return [(d, v) for d, v in points if isinstance(v, (int, float))]


def indicator_audit(data):
    registry = data.get("indicator_registry", {})
    rows = []
    for e in registry.get("indicators", []):
        adapter = (e.get("source") or {}).get("adapter", "")
        mechanism = REFRESH_MECHANISMS.get(adapter) or (
            REFRESH_MECHANISMS["derived"] if e.get("kind") == "derived"
            else REFRESH_MECHANISMS["autonomous_factor"]
            if e.get("kind") == "autonomous_factor"
            else "weekday release build")
        status = (e.get("freshness") or {}).get("status")
        rows.append({
            "id": e["id"], "kind": e.get("kind"),
            "economic_relevance": RELEVANCE.get(e.get("kind"), "analytical"),
            "source_url": (e.get("source") or {}).get("url"),
            "source_adapter": adapter or None,
            "source_availability": ("unavailable" if status == "source_unavailable"
                                    else "available"),
            "frequency": e.get("frequency"), "unit": e.get("unit"),
            "measure_type": e.get("measure_type"),
            "coverage": e.get("coverage"),
            "latest_observation": e.get("latest_observation"),
            "expected_publication_lag": e.get("expected_publication_lag"),
            "freshness_status": status,
            "freshness_reason": (e.get("freshness") or {}).get("reason"),
            "validation_status": e.get("validation_status"),
            "refresh_mechanism": mechanism,
            "dependencies": e.get("dependencies", []),
            "revision_policy": e.get("revision_policy"),
            "audit_verdict": ("retain_unavailable_explicit"
                              if status == "source_unavailable" else
                              "retain_under_review" if status == "under_review"
                              else "retain"),
        })
    by_status = {}
    for r in rows:
        by_status[r["freshness_status"]] = by_status.get(r["freshness_status"], 0) + 1
    return {"indicators": rows,
            "summary": {"audited": len(rows), "by_freshness_status": by_status,
                        "freshness_thresholds_changed": False,
                        "note": "Every registered indicator individually audited; "
                                "thresholds not adjusted to improve current share."}}


def monthly_coverage(data, meta):
    hist = _points(data, "historical/monthly:weighted_rate_percent")
    history = (meta or {}).get("history", {})
    discovery = history.get("bulletin_discovery", {})
    generated = (meta or {}).get("generated_at", "")[:10]
    last = hist[-1][0] if hist else None
    lag_months = None
    if last and generated:
        a, b = date.fromisoformat(last), date.fromisoformat(generated)
        lag_months = (b.year - a.year) * 12 + (b.month - a.month)
    return {
        "monthly_first": hist[0][0] if hist else None,
        "monthly_last": last,
        "distinct_months": len(hist),
        "latest_bulletin_reporting_end": discovery.get("reporting_end")
            or (history.get("workbook") or {}).get("reporting_end"),
        "bulletin_discovery_status": discovery.get("status"),
        "bulletin_change": discovery.get("change"),
        "lag_months_at_release": lag_months,
        "explanation": ("Monthly history is bounded by the latest validated "
                        "statistical-bulletin workbook; daily statistics are "
                        "not aggregated into manufactured monthly observations."),
        "monitor": "dynamic bulletin discovery on every weekday release; "
                   "rebuild only on a newer reporting period or changed workbook hash",
    }


def turnover_diagnostics(data):
    """Reported-cell interbank turnover vs official quarterly totals."""
    buckets = [k for k in data.get("series", {})
               if k.startswith(("interbank_deposits/daily:", "interbank_repo/daily:"))]
    by_day = {}
    for key in buckets:
        for day, value in _points(data, key):
            cell = by_day.setdefault(day, {"reported": 0, "sum_bn": 0.0})
            if isinstance(value, (int, float)):
                cell["reported"] += 1
                cell["sum_bn"] += value
    official = {r["quarter"]: r["value"] for r in data.get("quarterly_reviews", [])
                if r["indicator"] == "interbank_turnover_total"}
    quarters = {}
    for day, cell in sorted(by_day.items()):
        q = f"{day[:4]}-Q{(int(day[5:7]) - 1) // 3 + 1}"
        row = quarters.setdefault(q, {"quarter": q, "days": 0,
                                      "complete_days": 0, "reported_cells": 0,
                                      "eligible_cells": 0, "sum_bn": 0.0})
        row["days"] += 1
        row["reported_cells"] += cell["reported"]
        row["eligible_cells"] += len(buckets)
        row["sum_bn"] += cell["sum_bn"]
        if cell["reported"] == len(buckets):
            row["complete_days"] += 1
    rows = []
    for q in sorted(quarters):
        row = quarters[q]
        calc = round(row.pop("sum_bn") / 1000.0, 4)
        off = official.get(q)
        rows.append({**row, "calculated_trillion_uzs": calc,
                     "official_trillion_uzs": off,
                     "difference_trillion_uzs":
                         round(calc - off, 4) if off is not None else None,
                     "certified": False,
                     "note": "sum of reported cells only; blank cells are not "
                             "zero and suspected duplicate rows are preserved"})
    # Identical positive deposit/REPO bucket vectors.
    dep = {d: [dict(_points(data, f"interbank_deposits/daily:{b}")).get(d)
               for b in ("overnight", "days_2_7", "days_8_30", "over_30")]
           for d in by_day}
    repo = {d: [dict(_points(data, f"interbank_repo/daily:{b}")).get(d)
                for b in ("overnight", "days_2_7", "days_8_30", "over_30")]
            for d in by_day}
    duplicates = [d for d in sorted(by_day)
                  if dep[d] == repo[d] and any(
                      isinstance(v, (int, float)) and v > 0 for v in dep[d])]
    return {"quarters": rows, "identical_deposit_repo_days": duplicates,
            "duplicate_treatment": "preserved as published and flagged; "
                                   "attribution unprovable from the export alone"}


def decomposition_layers(data):
    dec = data.get("liquidity_decomposition", {})
    return {
        "layers": ["quarterly_average_stock_change",
                   "end_period_stock_change",
                   "cumulative_autonomous_flows"],
        "rule": "Cumulative quarterly flows are never reconciled directly "
                "against changes in quarterly-average stocks; each layer "
                "carries its own residual, published unexplained.",
        "quarterly_average": [
            {"quarter": q.get("quarter"),
             "delta_l_trillion_uzs": (q.get("identity") or {}).get("delta_l"),
             "residual_trillion_uzs": (q.get("identity") or {}).get("residual"),
             "autonomous_identified_trillion_uzs":
                 (q.get("autonomous") or {}).get("identified"),
             "autonomous_residual_trillion_uzs":
                 (q.get("autonomous") or {}).get("residual"),
             "completeness": (q.get("autonomous") or {}).get("completeness")}
            for q in dec.get("quarters", [])],
        "certified_daily_endpoints":
            dec.get("daily_endpoint_decompositions", [])[-3:],
    }


def vintage_archive(data, baseline, meta):
    """Prospective observation vintages: changed cells only, append-only.

    Seeded from the baseline snapshot as first-seen at this release; no
    historical availability is backfilled or invented.
    """
    previous = ((baseline or {}).get("programme4") or {}).get("vintages", {})
    records = list(previous.get("records", []))
    known = {(r["indicator"], r["period"]): r["value"] for r in records}
    release_id = (meta or {}).get("release_id")
    generated = (meta or {}).get("generated_at")
    base_series = (baseline or {}).get("series", {})
    added = revised = 0
    for key in sorted(data.get("series", {})):
        source = data["series"][key].get("source")
        source_hash = hashlib.sha256(
            json.dumps(data["series"][key]["points"]).encode()).hexdigest()
        base_points = dict(base_series.get(key, {}).get("points", []))
        for period, value in data["series"][key]["points"]:
            if (key, period) in known and known[(key, period)] == value:
                continue
            if period in base_points and base_points[period] == value \
                    and (key, period) not in known:
                continue  # unchanged baseline cell; archive is prospective
            elif (key, period) in known or period in base_points:
                kind = "revised"
                revised += 1
            else:
                kind = "first_seen"
                added += 1
            records.append({
                "indicator": key, "period": period, "value": value,
                "kind": kind, "first_retrieval": generated,
                "publication_date": None,
                "publication_date_note": "not published per observation by source",
                "source_url": source, "source_series_sha256": source_hash,
                "release_id": release_id})
            known[(key, period)] = value
    return {"records": records,
            "summary": {"records": len(records), "added_this_release": added,
                        "revised_this_release": revised,
                        "archive_started": previous.get("summary", {}).get(
                            "archive_started") or generated,
                        "basis": "prospective_only_no_backfilled_availability"}}


def _actual_at_step(data, target, origin, steps):
    if target == "derived:uzonia_policy_spread":
        rates = dict(_numeric(_points(data, "uzonia/daily:rate")))
        policy = data.get("policy", {}).get("intervals", [])
        points = []
        for day in sorted(rates):
            rate = next((v for a, b, v in policy if a <= day <= b), None)
            if rate is not None:
                points.append((day, rates[day] - rate))
    else:
        points = _numeric(_points(data, target))
    after = [p for p in points if p[0] > origin]
    return after[steps - 1] if len(after) >= steps else None


def forecast_performance(data):
    ops = data.get("forecast_operations", {})
    rows = []
    for vintage in ops.get("vintages", []):
        for cell in vintage.get("cells", []):
            actual = _actual_at_step(data, cell["id"], cell["origin"],
                                     cell["steps"])
            row = {"vintage_id": vintage["vintage_id"],
                   "forecast_date": vintage.get("asof"),
                   "origin": cell["origin"], "target": cell["id"],
                   "horizon": cell["horizon"],
                   "estimated_target_date": cell.get("estimated_target_date"),
                   "predicted": cell["central"], "method": cell["method"],
                   "model_version": vintage["vintage_id"],
                   "backtest_mae": cell.get("backtest_mae"),
                   "actual_latest_revised": actual[1] if actual else None,
                   "actual_date": actual[0] if actual else None,
                   "actual_first_published": None,
                   "first_published_note": "vintage archive prospective; "
                                           "first-published actual not yet recorded",
                   "matured": actual is not None}
            if actual:
                err = cell["central"] - actual[1]
                row.update({"error": round(err, 6),
                            "benchmark_error": round(err, 6),
                            "benchmark_note": "published method is the retained "
                                              "benchmark (B25 selection rule)",
                            "interval_coverage": {
                                lvl: (band[0] <= actual[1] <= band[1])
                                for lvl, band in cell.get("bands", {}).items()}})
            rows.append(row)
    matured = [r for r in rows if r["matured"]]
    metrics = {}
    for r in matured:
        m = metrics.setdefault((r["target"], r["horizon"]),
                               {"target": r["target"], "horizon": r["horizon"],
                                "n": 0, "abs": 0.0, "sq": 0.0, "bias": 0.0,
                                "cover80": 0})
        m["n"] += 1
        m["abs"] += abs(r["error"]); m["sq"] += r["error"] ** 2
        m["bias"] += r["error"]
        m["cover80"] += bool(r["interval_coverage"].get("80"))
    summary_rows = [{"target": m["target"], "horizon": m["horizon"], "n": m["n"],
                     "mae": round(m["abs"] / m["n"], 6),
                     "rmse": round((m["sq"] / m["n"]) ** 0.5, 6),
                     "bias": round(m["bias"] / m["n"], 6),
                     "coverage_80": round(m["cover80"] / m["n"], 4),
                     "verdict": "insufficient_matured" if m["n"] < 10 else "scored"}
                    for m in metrics.values()]
    return {"rows": rows, "metrics": summary_rows,
            "evaluation_bases": {
                "final_vintage_backtest": "B25 rolling-origin on final revised data (pseudo-real-time)",
                "reconstructed_real_time": "unavailable: no historical vintage archive exists to reconstruct from",
                "archived_real_time": "forecast vintages scored vs latest revised actual; first-published scoring begins with the prospective vintage archive"},
            "summary": {"forecast_cells_archived": len(rows),
                        "matured": len(matured),
                        "failures_published": True}}


def monetary_intelligence(data):
    structural = data.get("structural_liquidity", {})
    latest = structural.get("latest_available") or {}
    points = [p for p in structural.get("points", []) if p[1] is not None]
    momentum = None
    if len(points) >= 2:
        momentum = {"from": points[-2][0], "to": points[-1][0],
                    "delta_trillion_uzs": round((points[-1][1] - points[-2][1]) / 1000, 4),
                    "interval": "irregular certified endpoints; blank-provision days excluded, never zero-filled"}
    corr = _numeric(_points(data, "aggregate_liquidity/daily:correspondent"))
    absorption = _numeric(_points(data, "aggregate_liquidity/daily:absorption"))
    provision = dict(_numeric(_points(data, "aggregate_liquidity/daily:provision")))
    abs_ratio = None
    if corr and absorption:
        day = absorption[-1][0]
        corr_map = dict(corr)
        if day in corr_map and corr_map[day]:
            abs_ratio = {"date": day,
                         "absorption_to_correspondent": round(absorption[-1][1] / corr_map[day], 4),
                         "absorption_share_of_gross_operations":
                             round(absorption[-1][1] / (absorption[-1][1] + provision[day]), 4)
                             if day in provision and (absorption[-1][1] + provision[day]) else None,
                         "gross_share_note": "unavailable on blank-provision days; blank is not zero"}
    rates = _numeric(_points(data, "uzonia/daily:rate"))
    policy = data.get("policy", {}).get("intervals", [])
    spread = None
    if rates and policy:
        day, rate = rates[-1]
        pol = next((v for a, b, v in policy if a <= day <= b), None)
        if pol is not None:
            spread = {"date": day, "uzonia_percent": rate,
                      "policy_percent": pol, "spread_pp": round(rate - pol, 4)}
    concentration = data.get("concentration", [])
    dollarization=None
    mt=(data.get("monthly_tables") or {}).get("rows") or []
    if mt:
        last=mt[-1]; total_deposits=last["m2_bn_uzs"]-last["m0_bn_uzs"]
        if total_deposits>0:
            dollarization={"date":last["date"],
                "fx_deposits_bn_uzs":last["fx_deposits_bn_uzs"],
                "total_deposits_bn_uzs":round(total_deposits,3),
                "deposit_dollarization_share":round(last["fx_deposits_bn_uzs"]/total_deposits,4),
                "formula":"FX deposits / (M2 - M0)",
                "source":(data.get("monthly_tables") or {}).get("source_url")}
    unavailable = [
        {"id": "interest_rate_corridor_position", "status": "unavailable",
         "missing_input": "verified standing-facility/corridor bounds series",
         "formula": "(UZONIA - corridor floor) / (corridor ceiling - corridor floor)"},
        {"id": "credit_to_deposit_ratio", "status": "unavailable",
         "missing_input": "total bank loans and total bank deposits stocks",
         "formula": "loans / deposits"},
        {"id": "credit_dollarization", "status": "unavailable",
         "missing_input": "foreign-currency and total loan stocks",
         "formula": "FX loans / total loans"},
        {"id": "real_policy_rate", "status": "unavailable",
         "missing_input": "validated CPI inflation series (5% target is not a substitute)",
         "formula": "policy rate - CPI inflation (ex-post, labelled)"},
        {"id": "credit_growth_momentum", "status": "unavailable",
         "missing_input": "total bank loans stock history",
         "formula": "year-on-year change in loan stock"},
    ]
    return {
        "structural_liquidity_position": latest,
        "liquidity_momentum": momentum,
        "uzonia_policy_spread": spread,
        "liquidity_absorption_ratio": abs_ratio,
        "funding_concentration": concentration[-1] if concentration else None,
        "deposit_dollarization": dollarization,
        "unavailable": unavailable,
        "composite_score": None,
        "composite_note": "No arbitrary composite liquidity score; components "
                          "published individually until empirically validated.",
    }


CORROBORATED_ZERO_WINDOWS=[("2026-04-08","2026-05-31"),("2026-07-08","2026-08-31")]
def corroborated_zero(data):
    """Narrow derived-zero rule: official reviews state no provision demand
    in Apr-May and Jul-Aug 2026; first 7 days of each window excluded for
    possible term-provision spillover. Raw blank retained; certified series
    unchanged; values labelled derived/corroborated, never published zero."""
    corr=dict(_numeric(_points(data,"aggregate_liquidity/daily:correspondent")))
    dev=dict(_numeric(_points(data,"aggregate_liquidity/daily:reserve_deviation")))
    absb=dict(_numeric(_points(data,"aggregate_liquidity/daily:absorption")))
    prov=dict(_points(data,"aggregate_liquidity/daily:provision"))
    rows=[]
    for day in sorted(prov):
        if prov[day] is not None: continue
        if not any(a<=day<=b for a,b in CORROBORATED_ZERO_WINDOWS): continue
        if day in dev and day in absb:
            rows.append({"date":day,"provision_bn_uzs":0,
                         "provision_status":"derived_corroborated_zero",
                         "structural_liquidity_bn_uzs":round(dev[day]+absb[day],3),
                         "evidence":"CBU quarterly review: no demand for liquidity-providing operations in the month; 7-day spillover window excluded"})
    return {"windows":CORROBORATED_ZERO_WINDOWS,"rows":rows,
            "summary":{"derived_zero_days":len(rows),
                       "certified_series_changed":False,
                       "blanket_blank_equals_zero":False}}

def build_programme4(data, baseline, meta):
    cbuss = (meta or {}).get("cbuss_compatibility", {})
    return {
        "schema": 1,
        "programme": "4.0 post-audit remediation",
        "indicator_audit": indicator_audit(data),
        "monthly_coverage": monthly_coverage(data, meta),
        "cbuss": {"status": cbuss.get("status"),
                  "source_state": cbuss.get("source_state"),
                  "integration": cbuss.get("integration"),
                  "production_source": cbuss.get("production_source"),
                  "reason": cbuss.get("reason")},
        "turnover_diagnostics": turnover_diagnostics(data),
        "corroborated_zero": corroborated_zero(data),
        "monthly_tables": {k:(data.get("monthly_tables") or {}).get(k)
                           for k in ("status","source_url","index_url","unit",
                                     "stock_date_note","sha256","first","last",
                                     "observations","reason")},
        "decomposition_layers": decomposition_layers(data),
        "vintages": vintage_archive(data, baseline, meta),
        "forecast_performance": forecast_performance(data),
        "monetary_intelligence": monetary_intelligence(data),
        "self_maintenance": {
            "daily_monetary": "weekday release 13:45 UTC",
            "publication_discovery": "bulletin + quarterly review discovery every weekday release (daily schedule needs owner workflow change)",
            "historical_revision_checks": "every release vs baseline revision log; weekly audit workflows exist",
            "monthly_quarterly_availability": "checked every weekday release",
            "derived_recalculation": "on every verified input change (release build)",
            "forecast_generation": "every release; selection rerun in full",
            "forecast_evaluation": "when archived cells mature",
            "production_health": "public monitor after main deployments and weekday schedule",
            "workflow_owner_changes_needed": [
                "daily (incl. weekend) discovery cron in bulletin-discovery.yml",
                "equivalent browser-regression gate on dashboard-only publication if not already enforced"],
        },
    }


def summary(section):
    return {
        "schema": 1,
        "indicators_audited": section["indicator_audit"]["summary"]["audited"],
        "by_freshness_status": section["indicator_audit"]["summary"]["by_freshness_status"],
        "monthly_last": section["monthly_coverage"]["monthly_last"],
        "cbuss_source_state": section["cbuss"]["source_state"],
        "identical_deposit_repo_days": len(
            section["turnover_diagnostics"]["identical_deposit_repo_days"]),
        "vintage_records": section["vintages"]["summary"]["records"],
        "forecast_cells_archived":
            section["forecast_performance"]["summary"]["forecast_cells_archived"],
        "forecast_matured": section["forecast_performance"]["summary"]["matured"],
        "unavailable_intelligence_indicators":
            len(section["monetary_intelligence"]["unavailable"]),
    }


def validate_programme4(section, data, baseline, meta):
    rebuilt = build_programme4(data, baseline, meta)
    # Vintage archive depends on baseline records; compare everything else
    # exactly and the archive by record identity.
    for key in rebuilt:
        if key == "vintages":
            continue
        if section.get(key) != rebuilt[key]:
            raise ValueError(f"Programme4 section mismatch: {key}")
    if section["vintages"]["records"] != rebuilt["vintages"]["records"]:
        raise ValueError("Programme4 vintage archive mismatch")
    previous = ((baseline or {}).get("programme4") or {}).get("vintages", {})
    old = {(r["indicator"], r["period"], r["first_retrieval"])
           for r in previous.get("records", [])}
    new = {(r["indicator"], r["period"], r["first_retrieval"])
           for r in section["vintages"]["records"]}
    if not old <= new:
        raise ValueError("Vintage archive regressed")
    return True
