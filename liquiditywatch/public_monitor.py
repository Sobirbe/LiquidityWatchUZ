"""Read-only verification of the public Pages release against its persisted snapshot."""
import argparse
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

BASE = "https://sobirbe.github.io/LiquidityWatchUZ/"
FILES = ("snapshot.json", "index.html")
SOURCES = {"uzonia": 13, "aggregate_liquidity": 13, "interbank_deposits": 12, "interbank_repo": 12}
MAX_SNAPSHOT_AGE = timedelta(days=5)
MAX_DAILY_AGE = 10
MAX_BYTES = 8_000_000


def digest(payload):
    return sha256(payload).hexdigest()


def check_bundle(manifest_bytes, snapshot_bytes, index_bytes, expected, now=None):
    """A delivery/freshness check, not an independent validation of CBU observations."""
    now = now or datetime.now(timezone.utc)
    manifest = json.loads(manifest_bytes)
    snapshot = json.loads(snapshot_bytes)
    files = manifest["files"]
    if set(files) != set(FILES):
        raise ValueError("Unexpected release manifest file list")
    for name, payload in zip(FILES, (snapshot_bytes, index_bytes)):
        if files[name] != digest(payload):
            raise ValueError(f"Published {name} hash mismatch")
    if files["snapshot.json"] != expected["files"]["snapshot.json"]:
        raise ValueError("Published snapshot differs from persisted public-data snapshot")
    if snapshot["release"] != manifest["audit"] or manifest["generated_at"] != snapshot["release"]["generated_at"]:
        raise ValueError("Published audit and snapshot metadata disagree")
    meta = snapshot["release"]
    if meta["schema"] != 1:
        raise ValueError("Unexpected snapshot schema")
    # B07 release chain: legacy snapshots predate it; when present it must
    # agree across snapshot audit and manifest.
    if "release_id" in meta or "release_id" in manifest:
        if manifest.get("release_id") != meta.get("release_id"):
            raise ValueError("Manifest release ID disagrees with snapshot")
        if manifest.get("previous_release") != meta.get("previous_release"):
            raise ValueError("Previous-release chain disagrees across manifest and snapshot")
        if manifest.get("revision_log") != meta.get("revision_log"):
            raise ValueError("Revision log disagrees across manifest and snapshot")
        previous = meta.get("previous_release")
        if previous is not None:
            digest_value = str(previous.get("snapshot_sha256", ""))
            if len(digest_value) != 64 or any(c not in "0123456789abcdef" for c in digest_value):
                raise ValueError("Previous-release snapshot hash malformed")
        if len((meta.get("revision_log") or {}).get("examples", [])) > 25:
            raise ValueError("Revision log examples exceed the bound")
    generated = datetime.fromisoformat(meta["generated_at"])
    if generated.utcoffset() is None:
        raise ValueError("Snapshot timestamp has no timezone")
    if generated > now + timedelta(minutes=5):
        raise ValueError("Snapshot timestamp is in the future")
    if now - generated > MAX_SNAPSHOT_AGE:
        raise ValueError("Last successful snapshot verification is more than five days old")
    daily = meta["daily"]
    if len(daily) != len(SOURCES) or {r["source"]:r["sample_matches"] for r in daily} != SOURCES:
        raise ValueError("Expected four source audits and 50 matching sample cells")
    cutoffs = {}
    for row in daily:
        key = row["source"]
        last = date.fromisoformat(row["last"])
        if last > now.date() or (now.date() - last).days > MAX_DAILY_AGE:
            raise ValueError(f"Daily coverage needs attention: {key} ({last})")
        family = [s["points"] for k,s in snapshot["series"].items() if k.startswith(key + "/daily:")]
        if not family or any(not points or points[-1][0] != row["last"] for points in family):
            raise ValueError(f"Daily endpoint and audit disagree: {key}")
        cutoffs[key] = row["last"]
    monthly = meta["history"]["last"]
    monthly_series = [s["points"] for k,s in snapshot["series"].items() if k.startswith("historical/monthly:")]
    if len(monthly_series) != 3 or any(not points or points[-1][0] != monthly for points in monthly_series):
        raise ValueError("Monthly endpoint and audit disagree")
    registry_report = None
    registry = snapshot.get("indicator_registry")
    if registry is not None:
        entries = registry.get("indicators", [])
        ids = [entry.get("id") for entry in entries]
        expected_ids = set(snapshot["series"]) | {"policy", "borrow_top3", "lend_top3",
            "remittances", "derived:uzonia_policy_spread",
            "derived:implied_reserve_averaging_target"}
        if snapshot.get("structural_liquidity"):
            expected_ids.add("derived:structural_liquidity")
        if snapshot.get("liquidity_decomposition"):
            expected_ids.add("derived:liquidity_change_decomposition")
        if snapshot.get("liquidity_regimes"):
            expected_ids.add("derived:liquidity_regime")
        if snapshot.get("comparisons"):
            expected_ids.add("derived:indicator_comparisons")
        if snapshot.get("forecast_feasibility"):
            expected_ids.add("derived:forecast_feasibility")
        if snapshot.get("forecast_benchmarks"):
            expected_ids.add("derived:forecast_benchmarks")
        if snapshot.get("forecast_models"):
            expected_ids.add("derived:forecast_models")
        if snapshot.get("forecast_backtest"):
            expected_ids.add("derived:forecast_backtest")
        if snapshot.get("forecast_publication"):
            expected_ids.add("derived:forecast_publication")
        if snapshot.get("scenario_simulator"):
            expected_ids.add("derived:scenario_simulator")
        if snapshot.get("forecast_operations"):
            expected_ids.add("derived:forecast_operations")
        expected_ids.update(f"review:{row['indicator']}:{row['measure_type']}"
                            for row in snapshot.get("quarterly_reviews", []))
        expected_ids.update(
            f"factor:{factor['id']}" for factor in
            (snapshot.get("autonomous_factors") or {}).get("factors", []))
        if len(ids) != len(set(ids)) or set(ids) != expected_ids:
            raise ValueError("Indicator registry completeness mismatch")
        statuses = {}
        for entry in entries:
            status = entry["freshness"]["status"]
            if status not in ("current", "awaiting_publication", "delayed",
                              "source_unavailable", "under_review", "discontinued"):
                raise ValueError(f"Unknown indicator freshness status: {entry['id']}")
            statuses[status] = statuses.get(status, 0) + 1
            if entry["expected_publication_lag"]["basis"] != "operational_threshold_not_official_deadline":
                raise ValueError(f"Unlabelled expected-lag basis: {entry['id']}")
        if registry.get("summary", {}).get("indicators") != len(entries) or \
                registry["summary"].get("by_status") != dict(sorted(statuses.items())):
            raise ValueError("Indicator registry summary mismatch")
        if meta.get("indicator_registry") != registry["summary"]:
            raise ValueError("Indicator registry manifest summary mismatch")
        registry_report = registry["summary"]
    downloads = meta.get("downloads")
    downloads_report = None
    if downloads is not None:
        if downloads.get("schema") != 1 or \
                downloads.get("missing_value_rule") != \
                "blank with quality_flag, never zero" or \
                "liquiditywatch-data.xlsx" not in downloads.get("files", []) or \
                "codebook.csv" not in downloads.get("files", []):
            raise ValueError("Downloads manifest summary mismatch")
        if registry is not None and downloads.get("indicators") != \
                len(registry.get("indicators", [])):
            raise ValueError("Downloads indicator count mismatch")
        downloads_report = {k: downloads.get(k) for k in
                            ("indicators", "observations", "missing_values")}
    reconciliation = snapshot.get("structural_reconciliation")
    if reconciliation is not None:
        manifest_reconciliation = meta.get("structural_reconciliation") or {}
        if manifest_reconciliation.get("summary") != reconciliation.get("summary"):
            raise ValueError("Structural reconciliation manifest summary mismatch")
        if [row["quarter"] for row in manifest_reconciliation.get("quarters", [])] != \
                [row["quarter"] for row in reconciliation.get("quarters", [])]:
            raise ValueError("Structural reconciliation quarter coverage mismatch")
    autonomous_report = None
    autonomous = snapshot.get("autonomous_factors")
    if autonomous is not None:
        factors = autonomous.get("factors", [])
        observations = autonomous.get("observations", [])
        if autonomous.get("summary", {}).get("factors") != len(factors) or \
                autonomous["summary"].get("observations") != len(observations):
            raise ValueError("Autonomous-factor summary mismatch")
        if meta.get("autonomous_factors") != autonomous["summary"]:
            raise ValueError("Autonomous-factor manifest summary mismatch")
        for obs in observations:
            if obs["class"] != "observed_contribution" and \
                    obs["signed_liquidity_contribution"] is not None:
                raise ValueError(
                    "Non-contribution factor carries a signed contribution")
            if obs["class"] == "unavailable":
                raise ValueError("Unavailable factor has observations")
        autonomous_report = autonomous["summary"]
    decomposition_report = None
    decomposition = snapshot.get("liquidity_decomposition")
    if decomposition is not None:
        manifest_decomposition = meta.get("liquidity_decomposition") or {}
        if manifest_decomposition.get("summary") != decomposition.get("summary"):
            raise ValueError("Liquidity decomposition manifest summary mismatch")
        if [row["quarter"] for row in manifest_decomposition.get("quarters", [])] != \
                [row["quarter"] for row in decomposition.get("quarters", [])]:
            raise ValueError("Liquidity decomposition quarter coverage mismatch")
        for row in decomposition.get("quarters", []):
            account = row["autonomous_account"]
            factors = [c["factor"] for c in account["contributions"]]
            if "budget_operations_contribution" in factors and any(
                    f in factors for f in (
                        "treasury_single_account_contribution",
                        "ufrd_contribution",
                        "agricultural_fund_contribution")):
                raise ValueError("Budget total double counted with components")
            if abs(sum(c["value_trillion_uzs"]
                       for c in account["contributions"])
                   - account["identified_total_trillion_uzs"]) > 1e-9:
                raise ValueError("Autonomous identified total mismatch")
            for layer, waterfall in (row.get("waterfalls") or {}).items():
                cumulative = waterfall["start"]["value_trillion_uzs"]
                broken = False
                for step in waterfall["steps"]:
                    if step["kind"] == "unavailable_memo":
                        if step["value_trillion_uzs"] is not None:
                            raise ValueError(
                                "Unavailable memo step carries a value: "
                                f"{row['quarter']} {layer}")
                        continue
                    if step["value_trillion_uzs"] is None:
                        broken = True
                        if step["cumulative_after_trillion_uzs"] is not None:
                            raise ValueError(
                                "Unavailable step entered as zero: "
                                f"{row['quarter']} {layer}")
                        continue
                    if broken:
                        if step["cumulative_after_trillion_uzs"] is not None:
                            raise ValueError(
                                "Waterfall bridge continues past an "
                                f"unavailable step: {row['quarter']} {layer}")
                        continue
                    cumulative += step["value_trillion_uzs"]
                    if abs(cumulative
                           - step["cumulative_after_trillion_uzs"]) > 1e-9:
                        raise ValueError(
                            "Waterfall cumulative mismatch: "
                            f"{row['quarter']} {layer}")
                if waterfall["bridge_complete"] == broken:
                    raise ValueError(
                        "Waterfall bridge completeness mismatch: "
                        f"{row['quarter']} {layer}")
                if not broken and abs(
                        cumulative
                        - waterfall["end"]["value_trillion_uzs"]) > 1e-9:
                    raise ValueError(
                        "Waterfall does not reach its end value: "
                        f"{row['quarter']} {layer}")
        stocks = decomposition.get("certified_daily_stocks") or []
        if decomposition["summary"].get("certified_daily_stocks") != len(stocks):
            raise ValueError("Certified daily stock count mismatch")
        for stock in stocks:
            if abs(stock["C"] - stock["R"] + stock["A"] - stock["P"]
                   - stock["L"]) > 1e-9:
                raise ValueError(
                    f"Certified daily stock identity mismatch: {stock['date']}")
        decomposition_report = decomposition["summary"]
    breaks_report = None
    breaks = snapshot.get("structural_breaks")
    if breaks is not None:
        records = breaks.get("breaks", [])
        if breaks.get("summary", {}).get("breaks") != len(records):
            raise ValueError("Structural-break summary mismatch")
        if meta.get("structural_breaks") != breaks["summary"]:
            raise ValueError("Structural-break manifest summary mismatch")
        registry_ids = {e["id"] for e in
                        (snapshot.get("indicator_registry") or {}).get("indicators", [])}
        for record in records:
            if registry_ids and not set(record["affected_indicators"]) <= registry_ids:
                raise ValueError(f"Break affects unknown indicator: {record['id']}")
            if record["status"] == "scheduled" and (
                    record["model_use"]["dummy"] or record["model_use"]["sample_split"]):
                raise ValueError(f"Scheduled break treated as realised: {record['id']}")
            if record["status"] == "realised" and record["effective_date"] and \
                    record["effective_date"][:4] > str(now.year):
                raise ValueError(f"Future break treated as realised: {record['id']}")
            host = record["source"]["url"].split("/")[2]
            if host not in ("cbu.uz", "lex.uz"):
                raise ValueError(f"Break source not official: {record['id']}")
        breaks_report = breaks["summary"]
    commentary_report = None
    commentary = snapshot.get("commentary")
    if commentary is not None:
        items = commentary.get("items", [])
        if commentary.get("summary", {}).get("items") != len(items):
            raise ValueError("Commentary summary mismatch")
        if meta.get("commentary", {}).get("commentary_hash") != \
                commentary.get("commentary_hash"):
            raise ValueError("Commentary manifest hash mismatch")
        if meta.get("commentary", {}).get("input_snapshot_id") != \
                commentary.get("input_snapshot_id"):
            raise ValueError("Commentary input snapshot mismatch")
        for item in items:
            if item.get("claim_type") not in (
                    "observed", "accounting", "association",
                    "interpretation", "unavailable"):
                raise ValueError(f"Unknown commentary claim type: {item.get('id')}")
            for lang in ("uz", "en", "ru"):
                if not (item.get("text") or {}).get(lang):
                    raise ValueError(
                        f"Missing {lang} commentary text: {item.get('id')}")
        commentary_report = commentary["summary"]
    regimes_report = None
    regimes = snapshot.get("liquidity_regimes")
    if regimes is not None:
        if regimes.get("classification") != \
                "liquiditywatch_descriptive_rule_based":
            raise ValueError("Liquidity regimes must stay descriptive")
        if "not an official CBU assessment" not in \
                regimes.get("disclaimer", ""):
            raise ValueError("Liquidity regime disclaimer missing")
        if meta.get("liquidity_regimes") != regimes.get("summary"):
            raise ValueError("Liquidity regime manifest summary mismatch")
        valid = {"deficit", "near_balanced", "surplus_absorption_led",
                 "surplus_excess_led", "surplus_offsetting",
                 "insufficient_coverage", "unavailable",
                 "composition_unavailable"}
        for row in regimes.get("monthly", []):
            if row["regime"] not in valid:
                raise ValueError(f"Unknown monthly regime: {row['period']}")
            if row["regime"] in valid - {"insufficient_coverage",
                                         "unavailable"} and \
                    not row["eligible"]:
                raise ValueError(
                    f"Ineligible month classified: {row['period']}")
            if row["certified_days"] == 0 and \
                    row["mean_L_trillion_uzs"] is not None:
                raise ValueError(
                    f"Unavailable month carries a value: {row['period']}")
        for row in regimes.get("quarterly", []):
            if row["regime"] not in valid:
                raise ValueError(f"Unknown quarterly regime: {row['quarter']}")
        regimes_report = regimes["summary"]
    comparisons_report = None
    comparisons = snapshot.get("comparisons")
    if comparisons is not None:
        if comparisons.get("classification") != \
                "descriptive_matched_date_comparison":
            raise ValueError("Comparisons must stay descriptive")
        if "association, not a causal effect" not in \
                comparisons.get("disclaimer", ""):
            raise ValueError("Comparison association disclaimer missing")
        if meta.get("comparisons") != comparisons.get("summary"):
            raise ValueError("Comparison manifest summary mismatch")
        available = [e for e in comparisons.get("series", [])
                     if e.get("status") == "available"]
        if comparisons["summary"].get("series_available") != \
                len(available):
            raise ValueError("Comparison series count mismatch")
        if comparisons["summary"].get("unavailable") != \
                len(comparisons.get("unavailable", [])):
            raise ValueError("Comparison unavailable count mismatch")
        for row in comparisons.get("unavailable", []):
            if row.get("status") != "unavailable" or not row.get("reason"):
                raise ValueError(
                    f"Unavailable comparison series unlabelled: "
                    f"{row.get('id')}")
        ids = {e["id"] for e in comparisons.get("series", [])}
        for frequency, default in \
                (comparisons.get("defaults") or {}).items():
            if default.get("status") == "available" and \
                    not set(default.get("series", [])) <= ids:
                raise ValueError(
                    f"Comparison default series unknown: {frequency}")
            for pair in default.get("pairs", []):
                if pair["n"] < comparisons.get("min_correlation_n", 8) \
                        and (pair.get("pearson") is not None
                             or pair.get("spearman") is not None):
                    raise ValueError(
                        f"Correlation below minimum n: {frequency}")
        comparisons_report = comparisons["summary"]
    feasibility_report = None
    feasibility = snapshot.get("forecast_feasibility")
    if feasibility is not None:
        if feasibility.get("classification") != \
                "forecast_feasibility_audit_no_forecast_published":
            raise ValueError("Feasibility must publish no forecast")
        if "no forecast is published" not in \
                feasibility.get("disclaimer", ""):
            raise ValueError("Feasibility disclaimer missing")
        if meta.get("forecast_feasibility") != feasibility["summary"]:
            raise ValueError("Feasibility manifest summary mismatch")
        if feasibility.get("published_forecast") != \
                "unavailable_no_go_until_b25_b26":
            raise ValueError("Published forecast not gated")
        for target in feasibility.get("targets", []):
            for decision in target.get("decisions", {}).values():
                if decision.get("published_forecast") != \
                        "no_go_until_b25_b26":
                    raise ValueError(
                        "Published forecast not gated: "
                        f"{target.get('id')}")
        feasibility_report = feasibility["summary"]
    benchmarks_report = None
    benchmarks = snapshot.get("forecast_benchmarks")
    if benchmarks is not None:
        if benchmarks.get("classification") != \
                "experimental_benchmark_diagnostics_no_forecast":
            raise ValueError("Benchmarks must stay experimental")
        if benchmarks.get("current_origin_forecast_values") != \
                "not_published":
            raise ValueError("Current-origin forecast values published")
        if meta.get("forecast_benchmarks") != benchmarks["summary"]:
            raise ValueError("Benchmark manifest summary mismatch")
        for target in benchmarks.get("targets", []):
            if not any(d in ("go_research", "conditional_research")
                       for d in target.get("decisions", {}).values()):
                raise ValueError(
                    f"No-go target evaluated: {target.get('id')}")
        benchmarks_report = benchmarks["summary"]
    models_report = None
    models = snapshot.get("forecast_models")
    if models is not None:
        if models.get("classification") != \
                "experimental_model_specifications_no_forecast":
            raise ValueError("Models must stay experimental")
        if models.get("current_origin_forecast_values") != \
                "not_published":
            raise ValueError("Current-origin forecast values published")
        if meta.get("forecast_models") != models["summary"]:
            raise ValueError("Model manifest summary mismatch")
        for target in models.get("targets", []):
            if not any(d in ("go_research", "conditional_research")
                       for d in target.get("decisions", {}).values()):
                raise ValueError(
                    f"No-go target modelled: {target.get('id')}")
        models_report = models["summary"]
    backtest_report = None
    backtest = snapshot.get("forecast_backtest")
    if backtest is not None:
        if backtest.get("classification") != \
                "experimental_backtest_no_forecast_published":
            raise ValueError("Backtest must stay experimental")
        if backtest.get("current_origin_forecast_values") != \
                "not_published":
            raise ValueError("Current-origin forecast values published")
        if meta.get("forecast_backtest") != backtest["summary"]:
            raise ValueError("Backtest manifest summary mismatch")
        for target in backtest.get("targets", []):
            if not any(d in ("go_research", "conditional_research")
                       for d in target.get("decisions", {}).values()):
                raise ValueError(
                    f"No-go target backtested: {target.get('id')}")
            for selection in target.get("selections", {}).values():
                if selection.get("eligibility") == \
                        "eligible_for_b26" and selection.get(
                        "decision") != "go_research":
                    raise ValueError(
                        "Conditional target eligible for B26")
        backtest_report = backtest["summary"]
    publication_report = None
    publication = snapshot.get("forecast_publication")
    if publication is not None:
        if publication.get("classification") != \
                "model_projection_not_official":
            raise ValueError("Projection must not claim official status")
        if meta.get("forecast_publication") != publication["summary"]:
            raise ValueError("Publication manifest summary mismatch")
        for forecast in publication.get("forecasts", []):
            if forecast.get("label") != \
                    "model_projection_not_official":
                raise ValueError("Unlabelled projection published")
            if forecast.get("status") == "published" and \
                    set(forecast.get("bands") or {}) != \
                    {"50", "80", "95"}:
                raise ValueError("Published cell without bands")
        publication_report = publication["summary"]
    simulator_report = None
    simulator = snapshot.get("scenario_simulator")
    if simulator is not None:
        if simulator.get("classification") != \
                "accounting_simulation_not_prediction":
            raise ValueError("Simulator must stay accounting-only")
        if meta.get("scenario_simulator") != simulator["summary"]:
            raise ValueError("Simulator manifest summary mismatch")
        simulator_report = simulator["summary"]
    operations_report = None
    programme4 = snapshot.get("programme4")
    programme4_report = None
    if programme4 is not None:
        from liquiditywatch.programme4 import summary as programme4_summary
        if meta.get("programme4") != programme4_summary(programme4):
            raise ValueError("Programme4 manifest summary mismatch")
        if programme4["indicator_audit"]["summary"]["audited"] != len(
                snapshot.get("indicator_registry", {}).get("indicators", [])):
            raise ValueError("Programme4 indicator audit incomplete")
        programme4_report = meta.get("programme4")
    programme5 = snapshot.get("programme5")
    programme5_report = None
    if programme5 is not None:
        from liquiditywatch.programme5 import (
            summary as programme5_summary, validate_programme5)
        validate_programme5(programme5, snapshot)
        if meta.get("programme5") != programme5_summary(programme5):
            raise ValueError("Programme5 manifest summary mismatch")
        programme5_report = meta.get("programme5")
    programme6 = snapshot.get("programme6")
    programme6_report = None
    if programme6 is not None:
        from liquiditywatch.programme6 import (
            summary as programme6_summary, validate_programme6)
        archive = programme6.get("brief_archive") or []
        validate_programme6(
            programme6, snapshot, {"brief_archive": archive[:-1]})
        if meta.get("programme6") != programme6_summary(programme6):
            raise ValueError("Programme6 manifest summary mismatch")
        if programme6.get("composite_score") is not None:
            raise ValueError("Programme6 composite score must stay null")
        programme6_report = meta.get("programme6")
    operations = snapshot.get("forecast_operations")
    if operations is not None:
        if operations.get("classification") != \
                "forecast_operations_monitoring":
            raise ValueError("Operations classification mismatch")
        if meta.get("forecast_operations") != operations["summary"]:
            raise ValueError("Operations manifest summary mismatch")
        vintage_ids = [v.get("vintage_id")
                       for v in operations.get("vintages", [])]
        if len(vintage_ids) != len(set(vintage_ids)):
            raise ValueError("Duplicate forecast vintage")
        operations_report = operations["summary"]
    quarters = snapshot["concentration"]
    if not quarters or quarters[-1]["quarter"] != meta["concentration_latest"]:
        raise ValueError("Concentration endpoint and audit disagree")
    return {"snapshot_utc":meta["generated_at"],
            "release_id":meta.get("release_id"),
            "previous_release_id":(meta.get("previous_release") or {}).get("release_id"),
            "daily_through":cutoffs,
            "monthly_through":monthly, "concentration_through":meta["concentration_latest"],
            "sample_matches":sum(SOURCES.values()), "series":len(snapshot["series"]),
            "indicator_registry":registry_report,
            "autonomous_factors":autonomous_report,
            "liquidity_decomposition":decomposition_report,
            "structural_breaks":breaks_report,
            "commentary":commentary_report,
            "liquidity_regimes":regimes_report,
            "comparisons":comparisons_report,
            "forecast_feasibility":feasibility_report,
            "forecast_benchmarks":benchmarks_report,
            "forecast_models":models_report,
            "forecast_backtest":backtest_report,
            "forecast_publication":publication_report,
            "scenario_simulator":simulator_report,
            "forecast_operations":operations_report,
            "programme4":programme4_report,
            "programme5":programme5_report,
            "programme6":programme6_report,
            "downloads":downloads_report,
            "structural_reconciliation":(
                snapshot["structural_reconciliation"]["summary"]
                if snapshot.get("structural_reconciliation") else None),
            "structural_liquidity":(
                {"coverage":{k:snapshot["structural_liquidity"]["coverage"][k]
                             for k in ("first","last","observations","numeric","missing")},
                 "latest_available":snapshot["structural_liquidity"]["latest_available"]}
                if snapshot.get("structural_liquidity") else None),
            "snapshot_sha256":files["snapshot.json"]}


def fetch(name):
    request = Request(BASE + name + "?check=" + str(time.time_ns()),
                      headers={"User-Agent":"LiquidityWatch-public-monitor/1.0","Cache-Control":"no-cache"})
    with urlopen(request, timeout=20) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Unexpectedly large public release file")
    return data


def run(expected_path, attempts=3):
    expected = json.loads(Path(expected_path).read_text(encoding="utf-8"))
    for attempt in range(1, attempts + 1):
        try:
            return check_bundle(fetch("release.json"), fetch("snapshot.json"), fetch("index.html"), expected)
        except (OSError, URLError, ValueError, KeyError, TypeError, IndexError) as exc:
            print(f"Verification attempt {attempt}/{attempts} failed: {exc}", flush=True)
            if attempt == attempts:
                raise
            time.sleep(15 * attempt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", required=True, type=Path)
    args = parser.parse_args()
    report = run(args.expected)
    print(json.dumps(report, indent=2, ensure_ascii=False))
