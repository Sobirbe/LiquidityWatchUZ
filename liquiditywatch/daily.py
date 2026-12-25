"""Parse CBU full-history HTML exports, store originals and audit independently displayed rows."""
import argparse
import hashlib
import io
import json
import random
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from liquiditywatch.db import connect
from liquiditywatch.acquire import LISTS, acquire, validate_payload_type
from liquiditywatch.source_store import store_immutable

BASE = "https://cbu.uz/uz/monetary-policy/money-market-operations/"
MARKET_HEADERS = ("Sana","1 kun (overnayt)","2-7 kun","8-30 kun","30 kundan yuqori")
SOURCES = {
    "uzonia": ("uzonia", ("Sana","UZONIA","7-kunlik UZONIA","30-kunlik UZONIA","90-kunlik UZONIA","180-kunlik UZONIA","UZONIA indeks"),
               ("rate","rate_7d","rate_30d","rate_90d","rate_180d","index"), "2022-01-05"),
    "interbank_deposits": ("interbank-money-market", MARKET_HEADERS, ("overnight","days_2_7","days_8_30","over_30"), "2024-01-03"),
    "interbank_repo": ("interbank-repo-market", MARKET_HEADERS, ("overnight","days_2_7","days_8_30","over_30"), "2024-01-03"),
    "aggregate_liquidity": ("aggregate-liquidity", ("Sana","Umumiy likvidlik (MBdagi so‘mdagi vakillik h/v umumiy qoldig‘i)","Umumiy likvidlikning majburiy zaxiralash o‘rtachalash me’yoridan tafovuti","Markaziy bankning likvidlikni jalb etish operatsiyalari umumiy qoldig‘i","Markaziy bankning likvidlikni taqdim etish operatsiyalari umumiy qoldig‘i"),
                            ("correspondent","reserve_deviation","absorption","provision"), "2024-01-03"),
}
def page_url(source):
    return BASE+SOURCES[source][0]+"/"

def parse(source, payload):
    validate_payload_type(payload, "html")
    import pandas as pd  # lazy: metadata importers need no pandas
    _, headers, series, start = SOURCES[source]
    tables = pd.read_html(io.BytesIO(payload), keep_default_na=False, encoding="utf-8", thousands=None)
    candidates=[]
    for table in tables:
        columns=tuple(str(x).strip() for x in table.columns)
        if columns[:-1]==headers and columns[-1].startswith("Unnamed:") and all(str(v).strip()=="" for v in table.iloc[:,-1]):
            table=table.iloc[:,:-1]
            columns=columns[:-1]
        first=tuple(str(x).strip() for x in table.iloc[0]) if len(table) else ()
        if columns==headers:
            candidates.append(table)
        elif first==headers:
            candidates.append(table.iloc[1:])
    if len(candidates)!=1:
        raise ValueError(f"Expected exactly one matching table for {source}; found {len(candidates)}")
    seen={}
    bad=set()
    issues=[]
    for row in candidates[0].itertuples(index=False,name=None):
        if all(str(x).strip()=="" for x in row):
            continue
        try:
            day=datetime.strptime(str(row[0]).strip(), "%d.%m.%Y").date().isoformat()
            if not start<=day<=date.today().isoformat():
                raise ValueError("date outside declared coverage")
            values=tuple(Decimal(str(x).strip().replace(" ","").replace(",",".")) if str(x).strip() else None for x in row[1:])
            if any(v is not None and not v.is_finite() for v in values):
                raise ValueError("nonfinite value")
            if any(v is not None and v<0 and name!="reserve_deviation" for name,v in zip(series,values)):
                raise ValueError("unexpected negative")
        except (ValueError,ArithmeticError) as exc:
            issues.append(("quarantine",f"{row[0]}: {exc}"))
            # If a date parses, exclude any competing otherwise-valid row for that day.
            try: bad.add(datetime.strptime(str(row[0]).strip(), "%d.%m.%Y").date().isoformat())
            except ValueError: pass
            continue
        if day in seen:
            if seen[day]!=values:
                bad.add(day)
                issues.append(("quarantine",f"{day}: conflicting duplicate"))
            else:
                issues.append(("warning",f"{day}: exact duplicate"))
        else:
            seen[day]=values
    for day in bad: seen.pop(day,None)
    for day,values in seen.items():
        if all(v is None for v in values):
            issues.append(("warning",f"{day}: published empty"))
        if source=="aggregate_liquidity" and values[0] is not None and values[0]==values[1]:
            issues.append(("quarantine",f"{day}: reserve deviation equals balance"))
            bad.add(day)
    for day in bad: seen.pop(day,None)
    if not seen:
        raise ValueError("No valid dated rows")
    return seen,issues

def import_export(root,source,payload):
    root=Path(root)
    rows,issues=parse(source,payload)
    digest=hashlib.sha256(payload).hexdigest()
    target=root/"raw"/source/digest
    target.parent.mkdir(parents=True,exist_ok=True)
    store_immutable(target,payload,digest)
    url=page_url(source)+f"?mode=excel&list_id={LISTS[source]}"
    with connect(root/"observations.sqlite") as db:
        db.execute("INSERT OR IGNORE INTO source(id,url,definition) VALUES (?,?,?)",(source,url,"Daily CBU export; units per series catalog"))
        if db.execute("SELECT url FROM source WHERE id=?",(source,)).fetchone()[0]!=url:
            raise ValueError("Source URL conflict")
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES (?,?,?,?)",(source,digest,datetime.now(timezone.utc).isoformat(),str(target)))
        rid=db.execute("SELECT id FROM raw_file WHERE source_id=? AND sha256=?",(source,digest)).fetchone()[0]
        db.execute("DELETE FROM qa_result WHERE raw_id=?",(rid,))
        db.executemany("INSERT INTO qa_result(raw_id,severity,detail) VALUES (?,?,?)",[(rid,*issue) for issue in issues])
        # Separate blank cells from numeric zero by storing explicit status sentinel.
        db.executemany("INSERT OR IGNORE INTO observation(source_id,period,series,value,raw_id) VALUES (?,?,?,?,?)",[
            (source,day,"daily:"+name,str(v) if v is not None else "published_empty",rid)
            for day,values in rows.items() for name,v in zip(SOURCES[source][2],values)])
    return {"source":source,"sha256":digest,"dates":len(rows),"first":min(rows),"last":max(rows),"issues":len(issues),"quarantines":sum(i[0]=="quarantine" for i in issues)}

def audit_display(root,source,display_payload,export_payload,count):
    display,_=parse(source,display_payload)
    export,_=parse(source,export_payload)
    candidates=[(day,i,v) for day,values in sorted(display.items()) for i,v in enumerate(values) if v is not None]
    if len(candidates)<count: raise ValueError("Insufficient independent displayed observations")
    sample=random.Random(20261220).sample(candidates,count)
    digest=hashlib.sha256(export_payload).hexdigest()
    with connect(Path(root)/"observations.sqlite") as db:
        for day,i,value in sample:
            name="daily:"+SOURCES[source][2][i]
            if day not in export or export[day][i]!=value: raise ValueError(f"Export/display mismatch {source} {day} {name}")
            record=db.execute("SELECT o.value FROM observation o JOIN raw_file r ON o.raw_id=r.id WHERE o.source_id=? AND o.period=? AND o.series=? AND r.sha256=?",(source,day,name,digest)).fetchone()
            if not record or Decimal(record[0])!=value: raise ValueError(f"Database mismatch {source} {day} {name}")
    return count

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default="data")
    p.add_argument("--exports",type=Path,required=True,help="Directory of downloaded HTML XLS exports, named by official page slug")
    p.add_argument("--display",type=Path,help="Separate directory of source HTML pages for independent checks")
    a=p.parse_args()
    for source,(slug,*_) in SOURCES.items():
        payload=(a.exports/(slug+".xls")).read_bytes()
        summary=import_export(a.root,source,payload)
        if a.display:
            summary["sample_matches"]=audit_display(a.root,source,(a.display/(slug+".html")).read_bytes(),payload,13 if source in ("uzonia","aggregate_liquidity") else 12)
        print(json.dumps(summary))
if __name__=="__main__": main()
