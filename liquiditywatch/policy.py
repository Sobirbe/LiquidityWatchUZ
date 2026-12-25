"""Extract dated policy/refinancing intervals; retain explicit source validity."""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import subprocess
from liquiditywatch.db import connect
from liquiditywatch.history import ARCHIVES, Fetcher
from liquiditywatch.source_store import store_immutable

DATE=r"\d{2}\.\d{2}\.\d{4}"
PATTERN=re.compile(rf"^\s*({DATE})\s*[-–−]\s*({DATE}|…|\.{{3}})\s+([\d]+(?:[,.]\d+)?)\s*$")

def parse_policy(text,as_of):
    if "Table 3.1" not in text or "Period of validity" not in text or not re.search(r"(Refinancing|Policy) rate",text,re.I):
        raise ValueError("Unexpected policy table")
    rows={}
    for line in text.splitlines():
        m=PATTERN.fullmatch(line)
        if not m: continue
        a,b,v=m.groups()
        start=datetime.strptime(a,"%d.%m.%Y").date()
        end=datetime.strptime(b,"%d.%m.%Y").date() if re.fullmatch(DATE,b) else as_of
        rate=Decimal(v.replace(",","."))
        if not start<=end<=as_of or not 0<rate<=1000: raise ValueError("Invalid policy interval")
        row=(end,rate)
        if start in rows and rows[start]!=row: raise ValueError("Conflicting policy intervals")
        rows[start]=row
    if len(rows)<20 or min(rows)!=date(1994,5,2): raise ValueError("Unexpected historical coverage")
    result=sorted((start,*row) for start,row in rows.items())
    gaps=[]
    for previous,current in zip(result,result[1:]):
        if current[0]<=previous[1]: raise ValueError("Overlapping policy ranges")
        if current[0]>previous[1]+timedelta(days=1):
            gaps.append((previous[1]+timedelta(days=1),current[0]-timedelta(days=1)))
    return result,gaps

def import_policy(root,pdf,year):
    as_of=date(year,12,31)
    text=subprocess.check_output(["pdftotext","-layout",str(pdf),"-"],text=True)
    candidates=[]
    for num,page in enumerate(text.split("\f"),1):
        try: rows,gaps=parse_policy(page,as_of)
        except ValueError: continue
        candidates.append((num,rows,gaps))
    if len(candidates)!=1: raise ValueError(f"Expected one policy table, got {len(candidates)}")
    page,rows,gaps=candidates[0]
    payload=Path(pdf).read_bytes()
    digest=hashlib.sha256(payload).hexdigest()
    source=f"bulletin_policy_{year}"
    target=Path(root)/"raw"/source/digest
    target.parent.mkdir(parents=True,exist_ok=True)
    store_immutable(target,payload,digest)
    url=ARCHIVES[year][0]+f"#page={page}"
    with connect(Path(root)/"observations.sqlite") as db:
        db.execute("CREATE TABLE IF NOT EXISTS policy_interval(source_id TEXT NOT NULL REFERENCES source(id), start_date TEXT NOT NULL, end_date TEXT NOT NULL, rate_percent TEXT NOT NULL, raw_id INTEGER NOT NULL REFERENCES raw_file(id), PRIMARY KEY(source_id,start_date,raw_id))")
        db.execute("INSERT OR IGNORE INTO source(id,url,definition) VALUES(?,?,?)",(source,url,"Table 3.1, published policy/refinancing rate intervals; open final interval capped at bulletin year end"))
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES(?,?,?,?)",(source,digest,datetime.now(timezone.utc).isoformat(),str(target)))
        rid=db.execute("SELECT id FROM raw_file WHERE source_id=? AND sha256=?",(source,digest)).fetchone()[0]
        db.executemany("INSERT OR IGNORE INTO policy_interval VALUES(?,?,?,?,?)",[(source,str(a),str(b),str(v),rid) for a,b,v in rows])
    return {"edition":year,"page":page,"intervals":len(rows),"first":str(rows[0][0]),"last":str(rows[-1][1]),"gaps":[[str(a),str(b)] for a,b in gaps],"sha256":digest}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("year",type=int,choices=ARCHIVES)
    p.add_argument("--root",type=Path,default=Path("data"))
    p.add_argument("--pdf",type=Path)
    a=p.parse_args()
    pdf=a.pdf or a.root/f"bulletin-{a.year}.pdf"
    if not pdf.exists():
        pdf.parent.mkdir(parents=True,exist_ok=True)
        payload=Fetcher().fetch(ARCHIVES[a.year][0])
        if not payload.startswith(b"%PDF-"): raise ValueError("Expected PDF")
        pdf.write_bytes(payload)
    print(json.dumps(import_policy(a.root,pdf,a.year)),flush=True)
