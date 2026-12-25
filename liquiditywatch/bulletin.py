"""Extract monthly interbank deposit indicators from CBU English statistical bulletin table 4.1.1."""
import argparse
from calendar import month_name
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
from pathlib import Path
import re
import subprocess
from liquiditywatch.db import connect
from liquiditywatch.history_reconcile import reconcile_import
from liquiditywatch.source_store import store_immutable

ARCHIVES={
  2018:("https://cbu.uz/upload/medialibrary/1ae/Statistical-bulletin-of-the-Central-bank-of-Uzbekistan-_-2018-year.pdf",32),
  2019:("https://cbu.uz/upload/medialibrary/c0b/Statistical-bulletin-of-the-Central-bank-_-January_December-2019.pdf",40)
}
SERIES=("turnover_bn_uzs","weighted_rate_percent","outstanding_bn_uzs")

def parse(text,year):
    if "Table 4.1.1" not in text or "Interbank deposit operations" not in text:
        raise ValueError("Unexpected bulletin table")
    rows={}
    current=None
    for line in text.splitlines():
        words=re.split(r"\s{2,}",line.strip())
        if words and words[0] in (str(year-1),str(year)):
            current=int(words[0])
        elif words and words[0] in month_name[1:]:
            if current is None or len(words)!=4:
                raise ValueError("Unexpected month row")
            key=f"{current}-{list(month_name).index(words[0]):02d}-01"
            values=tuple(Decimal(v.replace(" ","").replace(",",".")) for v in words[1:])
            if any(not v.is_finite() or v<0 for v in values) or key in rows:
                raise ValueError("Invalid or duplicate monthly record")
            rows[key]=values
    years=(year,) if year==2022 else (year-1,year)
    expected={f"{y}-{m:02d}-01" for y in years for m in range(1,10 if year==2025 and y==2025 else 13)}
    if set(rows)!=expected:
        raise ValueError(f"Expected {len(expected)} monthly rows, found {len(rows)}; incomplete or unexpected dates")
    return rows

def import_bulletin(root,pdf,year):
    url,page=ARCHIVES[year]
    text=subprocess.check_output(["pdftotext","-f",str(page),"-l",str(page),"-layout",str(pdf),"-"],text=True)
    rows=parse(text,year)
    payload=Path(pdf).read_bytes()
    digest=hashlib.sha256(payload).hexdigest()
    root=Path(root)
    source=f"bulletin_interbank_{year}"
    path=root/"raw"/source/digest
    path.parent.mkdir(parents=True,exist_ok=True)
    store_immutable(path,payload,digest)
    retrieved_at=datetime.now(timezone.utc).isoformat()
    source_url=url+f"#page={page}"
    # One transaction: a failed reconciliation rolls back source, raw-file,
    # observation and revision writes, preserving the verified dataset.
    with connect(root/"observations.sqlite") as db:
        db.execute("""INSERT INTO source(id,url,definition) VALUES (?,?,?)
                      ON CONFLICT(id) DO UPDATE SET url=excluded.url,definition=excluded.definition""",
                   (source,source_url,"Table 4.1.1, monthly deposits in national currency"))
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES (?,?,?,?)",(source,digest,retrieved_at,str(path)))
        rid=db.execute("SELECT id FROM raw_file WHERE source_id=? AND sha256=?",(source,digest)).fetchone()[0]
        cells=[(k,"monthly:"+name,v) for k,values in rows.items() for name,v in zip(SERIES,values)]
        db.executemany("INSERT OR IGNORE INTO observation(source_id,period,series,value,raw_id) VALUES (?,?,?,?,?)",[(source,k,name,str(v),rid) for k,name,v in cells])
        reconcile_import(db,source_id=source,raw_id=rid,source_url=source_url,
                         source_sha256=digest,retrieved_at=retrieved_at,
                         reporting_end=f"{year}-12-01",cells=cells)
    return rows

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("year",type=int,choices=ARCHIVES)
    p.add_argument("pdf",type=Path)
    p.add_argument("--root",default="data")
    args=p.parse_args()
    rows=import_bulletin(args.root,args.pdf,args.year)
    print(f"{len(rows)} months, {len(rows)*3} values: {min(rows)} to {max(rows)}")
