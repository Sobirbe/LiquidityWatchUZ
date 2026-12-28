"""Build a validated, source-linked release; raw CBU files remain runner-local."""
import argparse
import copy
from datetime import date,datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from liquiditywatch.acquire import LISTS
from liquiditywatch.daily import SOURCES,page_url,import_export,audit_display,parse
from liquiditywatch.dashboard import load_data,render_data
from liquiditywatch.history import Fetcher,ARCHIVES,read_workbook
from liquiditywatch.bulletin_discovery import (
    STATISTICS_PAGE,discover_editions,latest_editions,select_validated_workbook,
    is_source_unavailable,SourceUnavailableError,
)
from liquiditywatch.policy import import_policy
from liquiditywatch.policy_workbook import locate,PAGE,import_workbook
from liquiditywatch.diagnostics import diagnose
from liquiditywatch.daily_definitions import validate_daily_definitions
from liquiditywatch.cbuss import probe_cbuss
from liquiditywatch.liquidity_review import import_reviews,INDICATORS as REVIEW_INDICATORS
from liquiditywatch.indicator_registry import (
    build_registry,expected_indicator_ids,load_research_input,validate_registry)
from liquiditywatch.structural_liquidity import (
    build_daily_series,summary as structural_summary,validate_structural,
)
from liquiditywatch.benchmark_reconciliation import (
    build_reconciliation,summary as reconciliation_summary,
    validate_reconciliation,
)
from liquiditywatch.autonomous_factors import (
    RESERVE_PAGE,build_autonomous_factors,
    summary as autonomous_summary,validate_autonomous_factors,
)
from liquiditywatch.liquidity_decomposition import (
    build_decomposition,summary as decomposition_summary,
    validate_decomposition,
)
from liquiditywatch.structural_breaks import (
    build_structural_breaks,summary as breaks_summary,
    validate_structural_breaks,
)
from liquiditywatch.commentary import (
    build_commentary,summary as commentary_summary,validate_commentary,
)
from liquiditywatch.liquidity_regimes import (
    build_regimes,summary as regimes_summary,validate_regimes,
)
from liquiditywatch.comparisons import (
    build_comparisons,summary as comparisons_summary,validate_comparisons,
)
from liquiditywatch.downloads import summary as downloads_summary
from liquiditywatch.forecast_feasibility import (
    build_feasibility,summary as feasibility_summary,
    validate_feasibility,
)
from liquiditywatch.forecast_benchmarks import (
    build_benchmarks,summary as benchmarks_summary,
    validate_benchmarks,
)
from liquiditywatch.forecast_models import (
    build_models,summary as models_summary,validate_models,
)
from liquiditywatch.forecast_backtest import (
    build_backtest,summary as backtest_summary,validate_backtest,
)
from liquiditywatch.forecast_publication import (
    build_publication,summary as publication_summary,
    validate_publication,
)
from liquiditywatch.scenario_simulator import (
    build_simulator,summary as simulator_summary,validate_simulator,
)
from liquiditywatch.forecast_operations import (
    build_operations,summary as operations_summary,
    validate_operations,
)
from liquiditywatch.monthly_tables import fetch_aggregates, fetch_bank_survey
from liquiditywatch.cpi import fetch_cpi
from liquiditywatch.programme5 import (
    build_programme5,summary as programme5_summary,validate_programme5,
)
from liquiditywatch.programme6 import (
    build_programme6,summary as programme6_summary,validate_programme6,
)
from liquiditywatch.programme4 import (
    build_programme4,summary as programme4_summary,validate_programme4,
)
from liquiditywatch.release_package import (
    atomic_package,failure_diagnostic,make_release_id,previous_release_metadata,
    revision_log,sha256_bytes,
)

HISTORICAL={"historical/monthly:"+name for name in ("turnover_bn_uzs","weighted_rate_percent","outstanding_bn_uzs")}
# B15 analytical homepage hierarchy, in display order. The outlook section
# stays explicitly unavailable: B22 feasibility/B23 benchmarks publish no
# future values until B25 backtesting and B26 interval validation.
HOMEPAGE={"schema":1,"sections":["current_conditions","structural_liquidity",
 "momentum_funding_pressure","policy_stance","drivers","history","outlook",
 "data_quality"],"outlook":"model_projection_eligible_cells_only"}
# B16 interactive contribution waterfall: three separate layers, an
# unavailable step breaks the bridge and is never entered as zero.
WATERFALL={"schema":1,"layers":["quarterly_identity","autonomous_account",
 "certified_daily_endpoints"],"unavailable_step":"breaks_bridge_not_zero",
 "residual":"hatched_labelled","daily_endpoints":"certified_dates_only"}
def validate(data,previous=None,today=None):
    homepage=data.get("release",{}).get("homepage")
    if homepage is not None and homepage!=HOMEPAGE:
        raise ValueError("Homepage manifest summary mismatch")
    waterfall=data.get("release",{}).get("waterfall")
    if waterfall is not None and waterfall!=WATERFALL:
        raise ValueError("Waterfall manifest summary mismatch")
    today=today or date.today()
    # A source_unavailable rebuild republishes the last verified snapshot
    # with derived sections recomputed; its observations are as old as the
    # baseline, so age checks measure from the baseline generation date.
    # Freshness/staleness presentation still uses the real calendar.
    as_of=today
    if (data.get("release",{}).get("source_availability",{}).get("status")
            =="source_unavailable" and previous):
        generated=(previous.get("release",{}).get("generated_at") or "")[:10]
        if generated: as_of=min(today,date.fromisoformat(generated))
    if data.get("release",{}).get("schema",1)!=1:
        raise ValueError("Unexpected candidate release schema")
    if previous and previous.get("release",{}).get("schema",1)>1:
        raise ValueError("Candidate schema regresses the verified baseline")
    series=data["series"]
    expected={source+"/daily:"+name for source,(_,_,names,_) in SOURCES.items() for name in names}
    if set(series)!=expected|HISTORICAL: raise ValueError("Unexpected or missing release series")
    for key,s in series.items():
        dates=[]
        for day,v in s["points"]:
            d=date.fromisoformat(day)
            if d>today or (v is not None and (not isinstance(v,(float,int)) or not math.isfinite(v))):
                raise ValueError(f"Invalid observation in {key}")
            dates.append(d)
        if not dates or dates!=sorted(set(dates)): raise ValueError(f"Invalid date order: {key}")
        if key in HISTORICAL:
            if dates[0]!=date(2017,1,1) or dates[-1]<date(2023,12,1):
                raise ValueError(f"Incomplete monthly history: {key}")
            months=[date(y,m,1) for y in range(2017,dates[-1].year+1) for m in range(1,13) if date(y,m,1)<=dates[-1]]
            if dates!=months: raise ValueError(f"Missing monthly dates: {key}")
            history=data.get("release",{}).get("history",{})
            if history and (history["last"]!=dates[-1].isoformat() or history["distinct_months"]!=len(dates)):
                raise ValueError(f"History manifest mismatch: {key}")
            workbook=history.get("workbook",{})
            expected_last=workbook.get("reporting_end") or workbook.get("last")
            if history and workbook.get("status")!="unavailable" and (
                    not expected_last or dates[-1]<date.fromisoformat(expected_last)):
                raise ValueError(f"Undeclared workbook coverage gap: {key}")
        elif (as_of-dates[-1]).days>10 or len(dates)<500:
            raise ValueError(f"Stale or incomplete daily series: {key}")
        if previous and key in previous["series"]:
            old=previous["series"][key]["points"]
            if (dates[0]>date.fromisoformat(old[0][0])
                    or dates[-1]<date.fromisoformat(old[-1][0])
                    or len(dates)<len(old)):
                raise ValueError(f"Coverage regressed: {key}")
    intervals=data["policy"]["intervals"]
    if not intervals or date.fromisoformat(intervals[-1][1])<as_of:
        raise ValueError("Policy coverage not current")
    for a,b,v in intervals:
        if a>b or not 0<v<=1000: raise ValueError("Invalid policy interval")
    if previous:
        old_quarters={r["quarter"] for r in previous["concentration"]}
        if not old_quarters<={r["quarter"] for r in data["concentration"]}:
            raise ValueError("Quarterly coverage regressed")
        old_intervals=previous["policy"]["intervals"]
        if old_intervals and (intervals[0][0]>old_intervals[0][0]
                              or intervals[-1][1]<old_intervals[-1][1]):
            raise ValueError("Policy coverage regressed")
    reviews=data.get("quarterly_reviews",[])
    seen=set()
    for row in reviews:
        key=(row["quarter"],row["indicator"],row["measure_type"])
        if key in seen: raise ValueError(f"Duplicate quarterly review observation: {key}")
        seen.add(key)
        expected=REVIEW_INDICATORS.get(row["indicator"])
        if expected!=(row["unit"],row["measure_type"]):
            raise ValueError(f"Incompatible quarterly review measure: {key}")
        year,quarter=row["quarter"].split("-Q")
        if date(int(year),(int(quarter)-1)*3+1,1)>today:
            raise ValueError(f"Future quarterly review observation: {key}")
        if not row["source"].startswith("https://cbu.uz/") or "#page=" not in row["source"]:
            raise ValueError(f"Quarterly review source lacks official page reference: {key}")
        if not isinstance(row["value"],(float,int)) or not math.isfinite(row["value"]):
            raise ValueError(f"Invalid quarterly review value: {key}")
    if previous:
        old_keys={(r["quarter"],r["indicator"],r["measure_type"])
                  for r in previous.get("quarterly_reviews",[])}
        if not old_keys<=seen:
            raise ValueError("Quarterly review coverage regressed")
        old_registry=previous.get("indicator_registry")
        if old_registry and data.get("indicator_registry") is not None:
            old_ids={e["id"] for e in old_registry.get("indicators",[])}
            if not old_ids<={e["id"] for e in data["indicator_registry"].get("indicators",[])}:
                raise ValueError("Indicator registry coverage regressed")
    structural=data.get("structural_liquidity")
    if previous and previous.get("structural_liquidity") and structural is None:
        raise ValueError("Structural liquidity coverage regressed")
    if structural is not None:
        validate_structural(structural,series,previous)
        manifest_summary=data.get("release",{}).get("structural_liquidity")
        if manifest_summary is not None and manifest_summary!=structural_summary(structural):
            raise ValueError("Structural liquidity manifest summary mismatch")
    reconciliation=data.get("structural_reconciliation")
    if previous and previous.get("structural_reconciliation") and reconciliation is None:
        raise ValueError("Structural reconciliation coverage regressed")
    if reconciliation is not None:
        if structural is None:
            raise ValueError("Structural reconciliation without identity series")
        validate_reconciliation(reconciliation,series,structural,
                                data.get("quarterly_reviews",[]),previous)
        manifest_summary=data.get("release",{}).get("structural_reconciliation")
        if manifest_summary is not None and manifest_summary!=reconciliation_summary(reconciliation):
            raise ValueError("Structural reconciliation manifest summary mismatch")
    autonomous=data.get("autonomous_factors")
    if previous and previous.get("autonomous_factors") and autonomous is None:
        raise ValueError("Autonomous-factor coverage regressed")
    if autonomous is not None:
        validate_autonomous_factors(
            autonomous,data.get("quarterly_reviews",[]),
            previous.get("autonomous_factors") if previous else None)
        manifest_summary=data.get("release",{}).get("autonomous_factors")
        if manifest_summary is not None and manifest_summary!=autonomous_summary(autonomous):
            raise ValueError("Autonomous-factor manifest summary mismatch")
    decomposition=data.get("liquidity_decomposition")
    if previous and previous.get("liquidity_decomposition") and decomposition is None:
        raise ValueError("Liquidity decomposition coverage regressed")
    if decomposition is not None:
        if structural is None or autonomous is None:
            raise ValueError("Liquidity decomposition without identity/factors")
        validate_decomposition(
            decomposition,series,structural,
            data.get("quarterly_reviews",[]),autonomous,previous)
        manifest_summary=data.get("release",{}).get("liquidity_decomposition")
        if manifest_summary is not None and manifest_summary!=decomposition_summary(decomposition):
            raise ValueError("Liquidity decomposition manifest summary mismatch")
    breaks=data.get("structural_breaks")
    if previous and previous.get("structural_breaks") and breaks is None:
        raise ValueError("Structural-break coverage regressed")
    if breaks is not None:
        validate_structural_breaks(
            breaks,expected_indicator_ids(data,load_research_input()),
            previous.get("structural_breaks") if previous else None,today=today)
        manifest_summary=data.get("release",{}).get("structural_breaks")
        if manifest_summary is not None and manifest_summary!=breaks_summary(breaks):
            raise ValueError("Structural-break manifest summary mismatch")
    regimes=data.get("liquidity_regimes")
    if previous and previous.get("liquidity_regimes") and regimes is None:
        raise ValueError("Liquidity regime coverage regressed")
    if regimes is not None:
        validate_regimes(
            regimes,data,
            previous.get("liquidity_regimes") if previous else None)
        manifest_summary=data.get("release",{}).get("liquidity_regimes")
        if manifest_summary is not None and manifest_summary!=regimes_summary(regimes):
            raise ValueError("Liquidity regime manifest summary mismatch")
    comparisons=data.get("comparisons")
    if previous and previous.get("comparisons") and comparisons is None:
        raise ValueError("Indicator comparison coverage regressed")
    if comparisons is not None:
        validate_comparisons(
            comparisons,data,load_research_input(),
            previous.get("comparisons") if previous else None)
        manifest_summary=data.get("release",{}).get("comparisons")
        if manifest_summary is not None and manifest_summary!=comparisons_summary(comparisons):
            raise ValueError("Indicator comparison manifest summary mismatch")
    feasibility=data.get("forecast_feasibility")
    if previous and previous.get("forecast_feasibility") and feasibility is None:
        raise ValueError("Forecast feasibility coverage regressed")
    if feasibility is not None:
        validate_feasibility(
            feasibility,data,load_research_input(),
            previous.get("forecast_feasibility") if previous else None)
        manifest_summary=data.get("release",{}).get("forecast_feasibility")
        if manifest_summary is not None and manifest_summary!=feasibility_summary(feasibility):
            raise ValueError("Forecast feasibility manifest summary mismatch")
    benchmarks=data.get("forecast_benchmarks")
    if previous and previous.get("forecast_benchmarks") and benchmarks is None:
        raise ValueError("Forecast benchmark coverage regressed")
    if benchmarks is not None:
        if feasibility is None:
            raise ValueError("Forecast benchmarks without feasibility audit")
        validate_benchmarks(
            benchmarks,data,load_research_input(),feasibility,
            previous.get("forecast_benchmarks") if previous else None)
        manifest_summary=data.get("release",{}).get("forecast_benchmarks")
        if manifest_summary is not None and manifest_summary!=benchmarks_summary(benchmarks):
            raise ValueError("Forecast benchmark manifest summary mismatch")
    models=data.get("forecast_models")
    if previous and previous.get("forecast_models") and models is None:
        raise ValueError("Forecast model coverage regressed")
    if models is not None:
        if feasibility is None:
            raise ValueError("Forecast models without feasibility audit")
        validate_models(
            models,data,load_research_input(),feasibility,
            previous.get("forecast_models") if previous else None)
        manifest_summary=data.get("release",{}).get("forecast_models")
        if manifest_summary is not None and manifest_summary!=models_summary(models):
            raise ValueError("Forecast model manifest summary mismatch")
    backtest=data.get("forecast_backtest")
    if previous and previous.get("forecast_backtest") and backtest is None:
        raise ValueError("Forecast backtest coverage regressed")
    if backtest is not None:
        if feasibility is None:
            raise ValueError("Forecast backtest without feasibility audit")
        validate_backtest(
            backtest,data,load_research_input(),feasibility,
            previous.get("forecast_backtest") if previous else None)
        manifest_summary=data.get("release",{}).get("forecast_backtest")
        if manifest_summary is not None and manifest_summary!=backtest_summary(backtest):
            raise ValueError("Forecast backtest manifest summary mismatch")
    publication=data.get("forecast_publication")
    if previous and previous.get("forecast_publication") and publication is None:
        raise ValueError("Forecast publication coverage regressed")
    if publication is not None:
        if feasibility is None or backtest is None:
            raise ValueError("Forecast publication without feasibility/backtest")
        validate_publication(
            publication,data,load_research_input(),feasibility,backtest,
            previous.get("forecast_publication") if previous else None)
        manifest_summary=data.get("release",{}).get("forecast_publication")
        if manifest_summary is not None and manifest_summary!=publication_summary(publication):
            raise ValueError("Forecast publication manifest summary mismatch")
    simulator=data.get("scenario_simulator")
    if previous and previous.get("scenario_simulator") and simulator is None:
        raise ValueError("Scenario simulator coverage regressed")
    if simulator is not None:
        validate_simulator(simulator,data)
        manifest_summary=data.get("release",{}).get("scenario_simulator")
        if manifest_summary is not None and manifest_summary!=simulator_summary(simulator):
            raise ValueError("Scenario simulator manifest summary mismatch")
    operations=data.get("forecast_operations")
    if previous and previous.get("forecast_operations") and operations is None:
        raise ValueError("Forecast operations coverage regressed")
    if operations is not None:
        if publication is None:
            raise ValueError("Forecast operations without publication")
        validate_operations(
            operations,data,load_research_input(),publication,
            previous.get("forecast_operations") if previous else None)
        manifest_summary=data.get("release",{}).get("forecast_operations")
        if manifest_summary is not None and manifest_summary!=operations_summary(operations):
            raise ValueError("Forecast operations manifest summary mismatch")
    commentary=data.get("commentary")
    if previous and previous.get("commentary") and commentary is None:
        raise ValueError("Commentary coverage regressed")
    if commentary is not None:
        validate_commentary(
            commentary,data,
            previous.get("commentary") if previous else None)
        manifest_summary=data.get("release",{}).get("commentary")
        if manifest_summary is not None and manifest_summary!=commentary_summary(commentary):
            raise ValueError("Commentary manifest summary mismatch")
    registry=data.get("indicator_registry")
    if registry is not None:
        validate_registry(registry,data,load_research_input())
        summary=data.get("release",{}).get("indicator_registry")
        if summary is not None and summary!=registry["summary"]:
            raise ValueError("Indicator registry manifest summary mismatch")
    downloads=data.get("release",{}).get("downloads")
    if downloads is not None and downloads!=downloads_summary(
            data,load_research_input()):
        raise ValueError("Downloads manifest summary mismatch")
    programme4=data.get("programme4")
    if previous and previous.get("programme4") and programme4 is None:
        raise ValueError("Programme4 coverage regressed")
    if programme4 is not None:
        validate_programme4(programme4,data,previous,data.get("release",{}))
        if data.get("release",{}).get("programme4") not in (None,programme4_summary(programme4)):
            raise ValueError("Programme4 manifest summary mismatch")
    programme5=data.get("programme5")
    if previous and previous.get("programme5") and programme5 is None:
        raise ValueError("Programme5 coverage regressed")
    if programme5 is not None:
        validate_programme5(programme5,data)
        if data.get("release",{}).get("programme5") not in (None,programme5_summary(programme5)):
            raise ValueError("Programme5 manifest summary mismatch")
        for key in ("bank_survey","cpi"):
            old=(previous or {}).get(key) or {}
            new=data.get(key) or {}
            if old.get("last") and (not new.get("last") or new["last"]<old["last"]):
                raise ValueError(f"{key} coverage regressed")
    programme6=data.get("programme6")
    if previous and previous.get("programme6") and programme6 is None:
        raise ValueError("Programme6 coverage regressed")
    if programme6 is not None:
        validate_programme6(
            programme6,data,(previous or {}).get("programme6"))
        if data.get("release",{}).get("programme6") not in (None,programme6_summary(programme6)):
            raise ValueError("Programme6 manifest summary mismatch")
        old_archive=((previous or {}).get("programme6") or {}).get("brief_archive") or []
        if len(programme6.get("brief_archive") or [])<min(len(old_archive),26):
            raise ValueError("Weekly brief archive regressed")
    cbuss=data.get("release",{}).get("cbuss_compatibility")
    if cbuss is not None and (cbuss.get("production_source")!="cbu_bulletin_fallback" or
                              cbuss.get("integration")!="not_integrated"):
        raise ValueError("CBUSS must remain unintegrated until exports are validated")
    return True

def read_previous(path):
    """Return (baseline, snapshot_sha256); the hash anchors the release chain."""
    if path is None: return None,None
    payload=Path(path).read_bytes()
    if not payload: raise ValueError("Empty baseline snapshot")
    data=json.loads(payload)
    if data.get("release",{}).get("schema")!=1: raise ValueError("Unexpected baseline schema")
    if not data.get("series"): raise ValueError("Baseline snapshot has no series")
    return data,sha256_bytes(payload)

def history_refresh_decision(baseline,fetcher,today=None):
    """Decide from the live listing whether verified history must be rebuilt.

    A newer reporting period or a changed workbook hash for the same period
    triggers a rebuild.  Discovery/validation failure preserves the baseline
    and is recorded; it never substitutes unverified candidates.
    """
    history=baseline["release"]["history"]
    workbook=history.get("workbook",{})
    try:
        discovery=discover_editions(fetcher)
        editions=latest_editions(discovery,today=today)
        selected=select_validated_workbook(
            editions,fetcher,
            lambda payload,expected_end,when: read_workbook(payload,expected_end=expected_end,today=when),
            today=today,
        )
    except Exception as exc:
        return False,{"status":"unavailable","source":STATISTICS_PAGE,
                      "reason":f"{type(exc).__name__}: {exc}",
                      "preserved_history_last":history.get("last")},None
    audit=dict(selected.audit)
    audit["discovered_editions"]=len(discovery.editions)
    audit["listing_quarantined"]=list(discovery.quarantined)
    previous_last=history.get("last")
    if previous_last is None or selected.edition.reporting_end.isoformat()>previous_last:
        audit["change"]="new_publication"
        return True,audit,selected
    if workbook.get("status")=="unavailable" or workbook.get("sha256")!=selected.sha256:
        audit["change"]="revised_or_previously_unavailable_publication"
        return True,audit,selected
    audit["change"]="unchanged"
    return False,audit,selected

def build(root,output,previous=None,full=False):
    baseline,baseline_sha256=read_previous(previous)
    try:
        return _build_live(root,output,baseline,baseline_sha256,full)
    except Exception as exc:
        # RemitWatch-style resilience: a cbu.uz transport failure must not
        # fail the release (or email Sobir) when a verified snapshot exists.
        # Derived sections are rebuilt from the last verified persisted
        # inputs so code fixes still serve; the data itself is unchanged
        # and generated_at stays at the baseline so freshness clocks and
        # staleness warnings keep telling the truth. Genuine validation or
        # code breaks are not transport failures and still fail loudly.
        if baseline is None or not is_source_unavailable(exc):
            raise
        print(json.dumps({"status":"source_unavailable",
                          "error_type":type(exc).__name__,
                          "change":"rebuilt_derived_from_last_verified_snapshot",
                          "baseline_release_id":baseline.get("release",{}).get("release_id")}),
              flush=True)
        return _build_from_baseline(output,baseline,baseline_sha256,exc)

def _build_live(root,output,baseline,baseline_sha256,full=False):
    root=Path(root)
    # B08: refuse to publish if any daily series lacks a verified
    # definition (stock/flow, currency, unit, blank semantics, evidence).
    validate_daily_definitions()
    fetcher=Fetcher()
    daily=[]
    payloads={}
    for source in SOURCES:
        base=page_url(source)
        payload=fetcher.fetch(base+f"?mode=excel&list_id={LISTS[source]}")
        payloads[source]=payload
        summary=import_export(root,source,payload)
        summary["sample_matches"]=audit_display(root,source,fetcher.fetch(base),payload,13 if source in ("uzonia","aggregate_liquidity") else 12)
        daily.append(summary)
        print(json.dumps(summary),flush=True)
    if sum(r["sample_matches"] for r in daily)!=50: raise ValueError("Source sample incomplete")
    history_dir=root/"bulletins"
    history_dir.mkdir(parents=True,exist_ok=True)
    discovery_audit=None
    selected_workbook=None
    if baseline is not None and not full:
        need_history,discovery_audit,selected_workbook=history_refresh_decision(baseline,fetcher)
        print(json.dumps({"bulletin_discovery":discovery_audit}),flush=True)
    else:
        need_history=True
        try:
            discovery=discover_editions(fetcher)
            selected_workbook=select_validated_workbook(
                latest_editions(discovery),fetcher,
                lambda payload,expected_end,when: read_workbook(
                    payload,expected_end=expected_end,today=when))
            discovery_audit=dict(selected_workbook.audit)
        except Exception as exc:
            discovery_audit={"status":"unavailable","source":STATISTICS_PAGE,
                             "reason":f"{type(exc).__name__}: {exc}"}
    if need_history:
        args=[sys.executable,"-m","liquiditywatch.history","--root",str(root),"--pdf-dir",str(history_dir),"--workbook","--fail-on-transport"]
        if not full: args.append("--allow-workbook-unavailable")
        proc=subprocess.run(args)
        if proc.returncode==75:
            raise SourceUnavailableError("history acquisition: cbu.uz transport failure")
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode,args)
        history=json.loads((root/"history-audit.json").read_text())
        with sqlite3.connect(root/"observations.sqlite") as db:
            history["source_hashes"]=[{"source":s,"url":u,"sha256":h} for s,u,h in db.execute("SELECT s.id,s.url,r.sha256 FROM source s JOIN raw_file r ON s.id=r.source_id WHERE s.id LIKE 'bulletin_interbank_%' ORDER BY s.id")]
    else:
        history=copy.deepcopy(baseline["release"]["history"])
        history["bulletin_discovery"]=discovery_audit
    pdf=history_dir/"bulletin-2023.pdf"
    if not pdf.exists():
        payload=fetcher.fetch(ARCHIVES[2023][0])
        if not payload.startswith(b"%PDF-"): raise ValueError("Invalid policy reference PDF")
        pdf.write_bytes(payload)
    policy_ref=import_policy(root,pdf,2023)
    url=locate(fetcher.fetch(PAGE))
    policy=import_workbook(root,url,fetcher.fetch(url,2_000_000),date.today())
    try:
        review_audit=import_reviews(root,fetcher)
        review_audit["status"]="validated"
    except Exception as exc:
        # A review-source failure must not break the daily release or
        # replace verified quarterly data with unverified candidates.
        review_audit={"status":"unavailable",
                      "source":"https://cbu.uz/en/monetary-policy/publications/money-market/",
                      "reason":f"{type(exc).__name__}: {exc}",
                      "preserved_observations":len(baseline.get("quarterly_reviews",[])) if baseline else 0}
    print(json.dumps({"liquidity_reviews":{k:review_audit.get(k) for k in ("status","editions_discovered","latest_quarter","reason")}}),flush=True)
    try:
        cbuss_audit=probe_cbuss()
    except Exception as exc:  # Monitoring must never break verified production data.
        cbuss_audit={"status":"unavailable","production_source":"cbu_bulletin_fallback",
                     "integration":"not_integrated",
                     "reason":f"probe failed: {type(exc).__name__}: {exc}"}
    print(json.dumps({"cbuss_compatibility":{k:cbuss_audit.get(k) for k in ("status","production_source","integration","reason")}}),flush=True)
    data=load_data(root/"observations.sqlite")
    if review_audit["status"]=="unavailable" and baseline is not None:
        data["quarterly_reviews"]=copy.deepcopy(baseline.get("quarterly_reviews",[]))
    if baseline is not None and not need_history:
        data["series"].update({k:v for k,v in baseline["series"].items() if k in HISTORICAL})
    aggregate_rows,aggregate_issues=parse("aggregate_liquidity",payloads["aggregate_liquidity"])
    quarantined_dates=sorted({issue[1][:10] for issue in aggregate_issues
                              if issue[0]=="quarantine"
                              and len(issue[1])>10 and issue[1][4]=="-" and issue[1][7]=="-"})
    try:
        reserve_page_payload=fetcher.fetch(RESERVE_PAGE,2_000_000)
    except Exception:
        reserve_page_payload=None
    meta={"schema":1,"generated_at":datetime.now(timezone.utc).isoformat(),
          "daily":daily,"history":history,"policy":policy,
          "policy_reference":policy_ref,"diagnostics":diagnose(payloads),
          "source":"Central Bank of Uzbekistan",
          "concentration_latest":data["concentration"][-1]["quarter"],
          "liquidity_reviews":review_audit,"cbuss_compatibility":cbuss_audit}
    return _finish_release(
        data,meta,aggregate_rows,quarantined_dates,
        {"workbook_payload":(selected_workbook.payload if selected_workbook else None),
         "workbook_url":(selected_workbook.url if selected_workbook else None),
         "reserve_page_payload":reserve_page_payload},
        baseline,baseline_sha256,output,fetcher=fetcher)

def _build_from_baseline(output,baseline,baseline_sha256,exc):
    """Rebuild derived sections from the last verified snapshot only.

    Raw inputs (series, reviews, policy, concentration, monthly tables)
    are copied unchanged from the persisted snapshot; every derived
    section is recomputed with current code and revalidated against the
    baseline, so a transport outage cannot publish unverified data and
    cannot silently drop coverage. generated_at is preserved from the
    baseline: the data is exactly as old as it was.
    """
    data={key:copy.deepcopy(baseline.get(key)) for key in
          ("series","quarterly_reviews","policy","concentration")}
    columns={}
    for name in ("correspondent","reserve_deviation","absorption","provision"):
        columns[name]=dict(data["series"][f"aggregate_liquidity/daily:{name}"]["points"])
    aggregate_rows={day:(columns["correspondent"].get(day),
                         columns["reserve_deviation"].get(day),
                         columns["absorption"].get(day),
                         columns["provision"].get(day))
                    for day in columns["correspondent"]}
    quarantined_dates=sorted(
        point[0] for point in
        (baseline.get("structural_liquidity") or {}).get("points",[])
        if "source_row_quarantined" in (point[3] or []))
    old=baseline.get("release",{})
    meta={key:copy.deepcopy(old.get(key)) for key in
          ("schema","generated_at","daily","history","policy",
           "policy_reference","diagnostics","source","concentration_latest",
           "liquidity_reviews","cbuss_compatibility")}
    meta["source_availability"]={
        "status":"source_unavailable","error_type":type(exc).__name__,
        "reason":"cbu.uz transport failure; derived sections rebuilt "
                 "from last verified snapshot, observations unchanged",
        "rebuilt_from_release_id":old.get("release_id")}
    extras={key:baseline.get(key) for key in
            ("monthly_tables","bank_survey","cpi")}
    return _finish_release(
        data,meta,aggregate_rows,quarantined_dates,
        {"workbook_payload":None,"workbook_url":None,
         "reserve_page_payload":None},
        baseline,baseline_sha256,output,extras=extras)

def _finish_release(data,meta,aggregate_rows,quarantined_dates,
                    autonomous_kwargs,baseline,baseline_sha256,output,
                    fetcher=None,extras=None):
    """Derive every section from verified inputs, validate, package."""
    structural=build_daily_series(
        aggregate_rows,
        source=data["series"]["aggregate_liquidity/daily:correspondent"]["source"],
        quarantined_dates=quarantined_dates)
    data["structural_liquidity"]=structural
    reconciliation=build_reconciliation(
        data["series"],structural,data.get("quarterly_reviews",[]))
    data["structural_reconciliation"]=reconciliation
    print(json.dumps({"structural_reconciliation":reconciliation["summary"]}),flush=True)
    print(json.dumps({"structural_liquidity":{
        "coverage":{k:structural["coverage"][k] for k in ("first","last","observations","numeric","missing")},
        "latest_available":structural["latest_available"],
        "missing_reasons":structural["coverage"]["missing_reasons"]}}),flush=True)
    autonomous=build_autonomous_factors(
        data.get("quarterly_reviews",[]),
        baseline=(baseline.get("autonomous_factors") if baseline else None),
        **autonomous_kwargs)
    data["autonomous_factors"]=autonomous
    print(json.dumps({"autonomous_factors":autonomous["summary"],
                      "audit":autonomous["audit"]}),flush=True)
    decomposition=build_decomposition(
        data["series"],structural,data.get("quarterly_reviews",[]),
        autonomous)
    data["liquidity_decomposition"]=decomposition
    print(json.dumps({"liquidity_decomposition":
                      decomposition["summary"]}),flush=True)
    breaks=build_structural_breaks()
    data["structural_breaks"]=breaks
    print(json.dumps({"structural_breaks":breaks["summary"]}),flush=True)
    regimes=build_regimes(data)
    data["liquidity_regimes"]=regimes
    print(json.dumps({"liquidity_regimes":regimes["summary"]}),flush=True)
    comparisons=build_comparisons(data,load_research_input())
    data["comparisons"]=comparisons
    print(json.dumps({"comparisons":comparisons["summary"]}),flush=True)
    feasibility=build_feasibility(data,load_research_input())
    data["forecast_feasibility"]=feasibility
    print(json.dumps({"forecast_feasibility":feasibility["summary"]}),flush=True)
    benchmarks=build_benchmarks(data,load_research_input(),feasibility)
    data["forecast_benchmarks"]=benchmarks
    print(json.dumps({"forecast_benchmarks":benchmarks["summary"]}),flush=True)
    models=build_models(data,load_research_input(),feasibility)
    data["forecast_models"]=models
    print(json.dumps({"forecast_models":models["summary"]}),flush=True)
    backtest=build_backtest(data,load_research_input(),feasibility)
    data["forecast_backtest"]=backtest
    print(json.dumps({"forecast_backtest":backtest["summary"]}),flush=True)
    publication=build_publication(data,load_research_input(),feasibility,backtest)
    data["forecast_publication"]=publication
    print(json.dumps({"forecast_publication":publication["summary"]}),flush=True)
    simulator=build_simulator(data)
    data["scenario_simulator"]=simulator
    print(json.dumps({"scenario_simulator":simulator["summary"]}),flush=True)
    operations=build_operations(
        data,load_research_input(),publication,
        baseline.get("forecast_operations") if baseline else None)
    data["forecast_operations"]=operations
    print(json.dumps({"forecast_operations":operations["summary"]}),flush=True)
    meta.update({
          "structural_liquidity":structural_summary(structural),
          "structural_reconciliation":reconciliation_summary(reconciliation),
          "autonomous_factors":autonomous_summary(autonomous),
          "autonomous_factor_audit":autonomous["audit"],
          "liquidity_decomposition":decomposition_summary(decomposition),
          "structural_breaks":breaks_summary(breaks),
          "liquidity_regimes":regimes_summary(regimes),
          "comparisons":comparisons_summary(comparisons),
          "forecast_feasibility":feasibility_summary(feasibility),
          "forecast_benchmarks":benchmarks_summary(benchmarks),
          "forecast_models":models_summary(models),
          "forecast_backtest":backtest_summary(backtest),
          "forecast_publication":publication_summary(publication),
          "scenario_simulator":simulator_summary(simulator),
          "forecast_operations":operations_summary(operations)})
    registry=build_registry(data,meta,load_research_input())
    meta["indicator_registry"]=registry["summary"]
    data["indicator_registry"]=registry
    commentary=build_commentary(data)
    data["commentary"]=commentary
    meta["commentary"]=commentary_summary(commentary)
    meta["downloads"]=downloads_summary(data,load_research_input())
    print(json.dumps({"downloads":meta["downloads"]}),flush=True)
    meta["homepage"]=HOMEPAGE
    meta["waterfall"]=WATERFALL
    print(json.dumps({"commentary":meta["commentary"]}),flush=True)
    meta["previous_release"]=previous_release_metadata(baseline,baseline_sha256)
    meta["revision_log"]=revision_log(baseline,data)
    meta["release_id"]=make_release_id(meta)
    if extras is not None:
        for key in ("monthly_tables","bank_survey","cpi"):
            data[key]=copy.deepcopy(extras.get(key)) or {
                "status":"unavailable","reason":"not in last verified snapshot","rows":[]}
    else:
        try:
            data["monthly_tables"]=fetch_aggregates(fetcher)
        except Exception as exc:
            data["monthly_tables"]=copy.deepcopy((baseline or {}).get("monthly_tables")) or {
                "status":"unavailable","reason":f"{type(exc).__name__}: {exc}","rows":[]}
        print(json.dumps({"monthly_tables":{k:data["monthly_tables"].get(k) for k in ("status","last","observations","reason")}}),flush=True)
        for key,fetch in (("bank_survey",lambda: fetch_bank_survey(fetcher)),
                          ("cpi",fetch_cpi)):
            try:
                data[key]=fetch()
            except Exception as exc:
                data[key]=copy.deepcopy((baseline or {}).get(key)) or {
                    "status":"unavailable","reason":f"{type(exc).__name__}: {exc}","rows":[]}
            print(json.dumps({key:{k:data[key].get(k) for k in ("status","last","observations","reason")}}),flush=True)
    programme4=build_programme4(data,baseline,meta)
    data["programme4"]=programme4
    meta["programme4"]=programme4_summary(programme4)
    print(json.dumps({"programme4":meta["programme4"]}),flush=True)
    programme5=build_programme5(data)
    data["programme5"]=programme5
    meta["programme5"]=programme5_summary(programme5)
    print(json.dumps({"programme5":meta["programme5"]}),flush=True)
    # Programme6 section must be JSON-round-trip stable: the candidate
    # package is verified by recomputing it from parsed snapshot.json.
    # Uzbek brief/divergence/cycle text is generated here, so wording
    # fixes in programme5/programme6 need a data release to go live.
    # External-review fixes (level-shift suppression, large-move flag,
    # policy-change counts) likewise publish through this release.
    # Retry after cbu.uz dropped the connection in run 33.
    programme6=build_programme6(data,(baseline or {}).get("programme6"))
    data["programme6"]=programme6
    meta["programme6"]=programme6_summary(programme6)
    print(json.dumps({"programme6":meta["programme6"]}),flush=True)
    data["release"]=meta
    validate(data,baseline)
    def write_package(staging):
        (staging/"snapshot.json").write_text(
            json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False))
        render_data(data,staging/"index.html")
        manifest={"release_id":meta["release_id"],
                  "generated_at":meta["generated_at"],
                  "previous_release":meta["previous_release"],
                  "revision_log":meta["revision_log"],
                  "files":{name:hashlib.sha256((staging/name).read_bytes()).hexdigest()
                           for name in ("snapshot.json","index.html")},
                  "audit":meta}
        (staging/"release.json").write_text(
            json.dumps(manifest,indent=2,ensure_ascii=False))
        (staging/".nojekyll").touch()
    # Staged, verified, then renamed: a failed candidate never touches the
    # last-known-good package, and an existing output is never overwritten.
    package=atomic_package(output,write_package)
    print(json.dumps({"release":meta["generated_at"],"release_id":meta["release_id"],
                      "previous_release_id":(meta["previous_release"] or {}).get("release_id"),
                      "revision_log":{k:v for k,v in meta["revision_log"].items() if k!="examples"},
                      "package":package,"series":len(data["series"]),
                      "indicator_registry":registry["summary"],
                      "historic_months":meta["history"]["distinct_months"],
                      "policy_conflicts":len(meta["policy"]["conflict_periods"]),
                      "sample_matches":sum(r.get("sample_matches",0) for r in meta.get("daily",[]))}),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--previous",type=Path)
    p.add_argument("--full",action="store_true")
    a=p.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="liquiditywatch-private-") as work:
            build(Path(work),a.output,a.previous,a.full)
    except Exception as exc:
        # Bounded structured diagnostic for the Actions log; the verified
        # production snapshot is untouched because persistence never ran.
        print(json.dumps({"failure":failure_diagnostic("release_build",exc)}),
              file=sys.stderr,flush=True)
        raise
