"""Cross-source diagnostics; never mark incomplete periods validated."""
from decimal import Decimal
from liquiditywatch.reconcile import compare
from liquiditywatch.daily import SOURCES, parse
from liquiditywatch.daily_definitions import check_combination

def diagnose(payloads):
    tables={s:parse(s,p)[0] for s,p in payloads.items()}
    d,r=tables["interbank_deposits"],tables["interbank_repo"]
    identical=sorted(day for day in d.keys()&r.keys() if d[day]==r[day] and any(v is not None and v>0 for v in d[day]))
    checks=[]
    for q,months,official in (("2026-Q2",("04","05","06"),175),("2026-Q3",("07","08","09"),160)):
        def inside(day): return day.startswith("2026-") and day[5:7] in months
        # Sum reported numeric cells only: does not establish that blanks are zero.
        n=sum(v for table in (d,r) for day,row in table.items() if inside(day) for v in row if v is not None)/Decimal(1000)
        checks.append({"quarter":q,"reported_cell_sum_trillion_uzs":str(n),"official":official,
                       **compare(n,official),"validated":False,
                       "reason":"Blank semantics, missing days, and possible copied rows not resolved",
                       "suspect_days":[day for day in identical if inside(day)]})
    liquidity=surplus_diagnostics(tables["aggregate_liquidity"])
    components=[]
    for source,table,official in (("deposits",d,"43.2"),("repo",r,"117")):
        amount=sum(v for day,row in table.items() if "2026-07-01"<=day<="2026-09-30" for v in row if v is not None)/Decimal(1000)
        components.append({"source":source,"quarter":"2026-Q3","reported_cell_sum_trillion_uzs":str(amount),
                           "official":official,**compare(amount,Decimal(official)),"validated":False})
    return {"identical_positive_market_rows":identical,"turnover_diagnostics":checks,
            "surplus_diagnostics":liquidity,"turnover_components":components,
            "daily_definition_audit":daily_definition_audit(tables)}

def surplus_diagnostics(rows):
    """Conditional surplus proxy, not an official methodology or certified series."""
    checks=[]
    for quarter,months,official in (("2026-Q2",("04","05","06"),"74.4"),("2026-Q3",("07","08","09"),"87.3")):
        period=[r for day,r in rows.items() if day.startswith("2026-") and day[5:7] in months]
        valid=[r for r in period if r[1] is not None and r[2] is not None]
        if not valid:
            continue
        # Hypothesis only: excess balance + absorption - provision, with blank provision treated as zero.
        proxy=sum(r[1]+r[2]-(r[3] if r[3] is not None else Decimal(0)) for r in valid)/len(valid)/Decimal(1000)
        checks.append({"quarter":quarter,"conditional_proxy_trillion_uzs":str(proxy),
                       "official":official,**compare(proxy,Decimal(official)),
                       "eligible_days":len(valid),"blank_provision_days":sum(r[3] is None for r in valid),
                       "validated":False,"blank_provision_treated_as_zero":True,
                       "definition_status":"under_review_blank_semantics",
                       "reason":"Blank-as-zero assumption, quarantined dates and official averaging convention not verified"})
    return checks


def daily_definition_audit(tables):
    """B08 evidence summary: blanks, zeros, suspect duplicate rows.

    Bounded and value-free: counts and dates only, so it can ride in the
    public release manifest.  Blank is reported as missing; no blank is
    converted to zero anywhere in this audit.
    """
    sources = {}
    for source, rows in tables.items():
        names = SOURCES[source][2]
        sources[source] = {
            "dates": len(rows),
            "first": min(rows) if rows else None,
            "last": max(rows) if rows else None,
            "all_blank_rows": sorted(
                day for day, values in rows.items()
                if all(value is None for value in values)),
            "series": {name: {
                "numeric": sum(1 for values in rows.values()
                               if values[index] is not None),
                "blank": sum(1 for values in rows.values()
                             if values[index] is None),
                "zero": sum(1 for values in rows.values()
                            if values[index] == 0),
            } for index, name in enumerate(names)},
        }
    deposits = tables.get("interbank_deposits", {})
    repo = tables.get("interbank_repo", {})
    identical = sorted(
        day for day in deposits.keys() & repo.keys()
        if deposits[day] == repo[day]
        and any(value is not None and value > 0 for value in deposits[day]))
    # Turnover buckets may be summed with each other (one flow class, one
    # currency, one unit); mixing them with outstanding stocks is refused.
    turnover_class = check_combination(
        [f"{source}/daily:{name}"
         for source in ("interbank_deposits", "interbank_repo")
         for name in SOURCES[source][2]])
    return {
        "verified_on": "2026-12-25",
        "blank_policy": "blank_is_missing_never_zero",
        "numeric_zero_cells": sum(
            item["zero"] for source in sources.values()
            for item in source["series"].values()),
        "identical_positive_deposit_repo_rows": identical,
        "identical_rows_status": "suspect_unresolved_not_corrected",
        "turnover_combination_class": list(turnover_class),
        "sources": sources,
    }
