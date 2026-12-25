"""Locate official workbook and inspect its structure before enabling ingestion."""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import urljoin,urlsplit
from lxml import html
from openpyxl import load_workbook
from liquiditywatch.history import Fetcher
from liquiditywatch.acquire import check_url
from liquiditywatch.db import connect
from liquiditywatch.policy import DATE
from liquiditywatch.source_store import store_immutable

PAGE="https://cbu.uz/en/monetary-policy/refinancing-rate/"

def locate(payload):
    tree=html.fromstring(payload)
    candidates=set()
    for a in tree.xpath("//a[@href]"):
        url=urljoin(PAGE,a.get("href"))
        if urlsplit(url).path.lower().endswith(".xlsx"):
            check_url(url)
            if "policy rate" in a.text_content().lower() or "policy rate" in a.get("title","").lower():
                candidates.add(url)
    if not candidates:
        for a in tree.xpath("//a[@href]"):
            url=urljoin(PAGE,a.get("href"))
            if urlsplit(url).hostname=="cbu.uz" and urlsplit(url).path.lower().endswith(".xlsx"):
                check_url(url)
                candidates.add(url)
    if len(candidates)!=1: raise ValueError(f"Expected unique policy workbook, found {len(candidates)}")
    return candidates.pop()

SHEETS={"policy rate","asosiy stavka","асосий ставка","основная ставка"}
INTERVAL=re.compile(rf"^\s*({DATE})\s*[-–—−]\s*({DATE}|…|\.{{3}})\s*$")

def read_intervals(payload,as_of):
    wb=load_workbook(io.BytesIO(payload),read_only=True,data_only=True)
    editions={}
    try:
        if not SHEETS.issubset(wb.sheetnames): raise ValueError("Expected four translated policy sheets")
        for name in SHEETS:
            sheet=wb[name]
            rows={}
            opened=0
            for value,rate,*_ in sheet.iter_rows(min_col=1,max_col=2,values_only=True):
                match=INTERVAL.fullmatch(str(value)) if value is not None else None
                if not match:
                    if value is not None and re.search(DATE,str(value)): raise ValueError("Unparsed dated row")
                    continue
                a,b=match.groups()
                start=datetime.strptime(a,"%d.%m.%Y").date()
                if re.fullmatch(DATE,b):
                    end=datetime.strptime(b,"%d.%m.%Y").date()
                else:
                    end=as_of
                    opened+=1
                v=Decimal(str(rate).replace(",","."))
                if not start<=end<=as_of or not v.is_finite() or not 0<v<=1000:
                    raise ValueError("Invalid interval")
                if start in rows and rows[start]!=(end,v): raise ValueError("Conflicting duplicate")
                rows[start]=(end,v)
            if opened!=1 or len(rows)<32 or min(rows)!=date(1994,5,2):
                raise ValueError(f"Unexpected workbook coverage/sheet {name}")
            editions[name]=sorted((a,b,v) for a,(b,v) in rows.items())
    finally: wb.close()
    rows=editions["policy rate"]
    if any(r!=rows for r in editions.values()): raise ValueError("Translated sheets disagree")
    gaps=[]
    for a,b in zip(rows,rows[1:]):
        if b[0]<=a[1]: raise ValueError("Overlapping intervals")
        if b[0]>a[1]+timedelta(days=1): gaps.append((str(a[1]+timedelta(days=1)),str(b[0]-timedelta(days=1))))
    if rows[-1][1]!=as_of: raise ValueError("Workbook current interval not last")
    return rows,gaps

def compare_bulletin(db,rows):
    """Compare full common coverage, including explicit gaps, without extrapolation."""
    old=db.execute("SELECT start_date,end_date,rate_percent FROM policy_interval WHERE source_id='bulletin_policy_2023' AND raw_id=(SELECT max(raw_id) FROM policy_interval WHERE source_id='bulletin_policy_2023') ORDER BY start_date").fetchall()
    if not old: raise ValueError("2023 bulletin not available")
    cutoff=date(2023,12,31)
    def expanded(intervals):
        result={}
        for a,b,v in intervals:
            d=a
            while d<=min(b,cutoff):
                result[d]=v
                d+=timedelta(days=1)
        return result
    current=expanded(rows)
    expected=expanded([(date.fromisoformat(a),date.fromisoformat(b),Decimal(v)) for a,b,v in old])
    conflicts=[]
    matches=0
    for d in sorted(current.keys()|expected.keys()):
        a,b=expected.get(d),current.get(d)
        if a==b:
            matches+=1
            continue
        vals=(str(a) if a is not None else None,str(b) if b is not None else None)
        if conflicts and conflicts[-1][1]+timedelta(days=1)==d and conflicts[-1][2:]==vals:
            conflicts[-1]=(conflicts[-1][0],d,*vals)
        else:
            conflicts.append((d,d,*vals))
    return matches,[(str(a),str(b),v1,v2) for a,b,v1,v2 in conflicts]

def import_workbook(root,url,payload,as_of):
    rows,gaps=read_intervals(payload,as_of)
    digest=hashlib.sha256(payload).hexdigest()
    source="policy_rate_workbook"
    root=Path(root)
    target=root/"raw"/source/digest
    target.parent.mkdir(parents=True,exist_ok=True)
    store_immutable(target,payload,digest)
    with connect(root/"observations.sqlite") as db:
        compared,conflicts=compare_bulletin(db,rows)
        db.execute("INSERT OR IGNORE INTO source(id,url,definition) VALUES(?,?,?)",(source,url,"Policy/refinancing intervals from current CBU workbook; open end capped at retrieval date"))
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES(?,?,?,?)",(source,digest,datetime.now(timezone.utc).isoformat(),str(target)))
        rid=db.execute("SELECT id FROM raw_file WHERE source_id=? AND sha256=?",(source,digest)).fetchone()[0]
        db.execute("CREATE TABLE IF NOT EXISTS policy_workbook_audit(raw_id INTEGER NOT NULL REFERENCES raw_file(id), observed_through TEXT NOT NULL, url TEXT NOT NULL, PRIMARY KEY(raw_id,observed_through))")
        db.execute("INSERT OR IGNORE INTO policy_workbook_audit VALUES(?,?,?)",(rid,str(as_of),url))
        db.execute("CREATE TABLE IF NOT EXISTS policy_conflict(raw_id INTEGER NOT NULL REFERENCES raw_file(id), start_date TEXT NOT NULL, end_date TEXT NOT NULL, bulletin_rate TEXT, workbook_rate TEXT, PRIMARY KEY(raw_id,start_date))")
        db.execute("DELETE FROM policy_conflict WHERE raw_id=?",(rid,))
        db.executemany("INSERT INTO policy_conflict VALUES(?,?,?,?,?)",[(rid,*row) for row in conflicts])
        db.execute("UPDATE source SET url=? WHERE id=?",(url,source))
        db.executemany("INSERT OR REPLACE INTO policy_interval VALUES(?,?,?,?,?)",[(source,str(a),str(b),str(v),rid) for a,b,v in rows])
    return {"url":url,"sha256":digest,"first":str(rows[0][0]),"last":str(rows[-1][1]),"intervals":len(rows),"gaps":gaps,"sheet_matches":4,"bulletin_day_matches":compared,"conflict_periods":conflicts,"conflict_policy":"quarantine disputed dates from dashboard","current_rate":str(rows[-1][2]),"current_since":str(rows[-1][0])}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path("data"))
    a=p.parse_args()
    f=Fetcher()
    url=locate(f.fetch(PAGE))
    payload=f.fetch(url,2_000_000)
    print(json.dumps(import_workbook(a.root,url,payload,date.today())),flush=True)

if __name__=="__main__": main()
