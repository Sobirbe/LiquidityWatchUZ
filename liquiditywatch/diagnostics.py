"""Cross-source diagnostics; never mark incomplete periods validated."""
from decimal import Decimal
from liquiditywatch.reconcile import compare
from liquiditywatch.daily import parse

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
    return {"identical_positive_market_rows":identical,"turnover_diagnostics":checks}
