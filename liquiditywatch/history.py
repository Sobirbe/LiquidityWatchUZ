"""Backfill the CBU annual bulletin series without publishing raw data."""
import argparse
from collections import defaultdict
from decimal import Decimal
import hashlib
import io
from calendar import month_name
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit
from lxml import html
from openpyxl import load_workbook
from liquiditywatch.db import connect
import json
from pathlib import Path
import subprocess
import time
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
from urllib.robotparser import RobotFileParser
from liquiditywatch.acquire import SafeRedirect, check_url
from liquiditywatch.bulletin import ARCHIVES, import_bulletin, SERIES, parse

ARCHIVES.update({
    2020: ("https://cbu.uz/upload/medialibrary/de1/Statistical-bulletin-of-the-Central-bank-_-January_December-2020.pdf", None),
    2021: ("https://cbu.uz/upload/medialibrary/565/Statistical-bulletin-of-the-Central-bank-2021.pdf", None),
    2022: ("https://cbu.uz/upload/medialibrary/80a/kmj1oboj5b95pwh8bpso8a1zr07j8jxa/Statistical-bulletin-of-CBU-_-2022.pdf", None),
    2023: ("https://cbu.uz/upload/medialibrary/6c5/r4mfaursxaesmariup8yewg1calb1c7v/Statistical-bulletin-of-CBU-_-2023.pdf", None),
})

AGENT = "LiquidityWatchUZ (https://github.com/Sobirbe/LiquidityWatchUZ)"

class Fetcher:
    def __init__(self):
        self.opener=build_opener(SafeRedirect())
        self.robots=RobotFileParser()
        with self.opener.open(Request("https://cbu.uz/robots.txt",headers={"User-Agent":AGENT}),timeout=30) as r:
            self.robots.parse(r.read(1_000_000).decode().splitlines())
    def fetch(self,url,limit=50_000_000):
        check_url(url)
        if not self.robots.can_fetch(AGENT,url):
            raise PermissionError("CBU robots.txt disallows source")
        for attempt in range(3):
            time.sleep((3,15,30)[attempt])
            try:
                with self.opener.open(Request(url,headers={"User-Agent":AGENT}),timeout=90) as r:
                    payload=r.read(limit+1)
                break
            except HTTPError as exc:
                if exc.code not in (500,502,503,504) or attempt==2: raise
            except (URLError,TimeoutError,ConnectionError):
                if attempt==2: raise
        if not payload or len(payload)>limit: raise ValueError("Invalid response size")
        return payload

def find_page(pdf, year):
    """Find the unique complete table, not the table-of-contents entry."""
    text=subprocess.check_output(["pdftotext","-layout",str(pdf),"-"],text=True)
    matches=[]
    for number,page in enumerate(text.split("\f"),1):
        if "Table 4.1.1" not in page or "Interbank deposit operations" not in page:
            continue
        try: parse(page,year)
        except (ValueError,ArithmeticError): continue
        matches.append(number)
    if len(matches)!=1:
        raise ValueError(f"{year}: expected exactly one complete deposit table, got {matches}")
    return matches[0]

def reconcile_editions(editions):
    by_period=defaultdict(list)
    for year,rows in sorted(editions.items()):
        for month,values in rows.items():
            by_period[month].append((year,values))
    matches=conflicts=0
    disputed=[]
    for month,versions in sorted(by_period.items()):
        for i,name in enumerate(SERIES):
            if len(versions)<2: continue
            if len({values[i] for _,values in versions})==1:
                matches+=1
            else:
                conflicts+=1
                disputed.append({"period":month,"series":name,"editions":[y for y,_ in versions]})
    months=sorted(by_period)
    expected=[f"{y}-{m:02d}-01" for y in range(int(months[0][:4]),int(months[-1][:4])+1) for m in range(1,13)]
    return {"first":months[0],"last":months[-1],"distinct_months":len(months),
            "distinct_cells":len(months)*len(SERIES),"overlap_match_cells":matches,
            "overlap_conflict_cells":conflicts,"conflicts":disputed,
            "missing_months":[m for m in expected if months[0]<=m<=months[-1] and m not in by_period]}


WORKBOOK_PAGE = "https://cbu.uz/en/statistics/buleten/4696524/"

def locate_workbook(payload):
    candidates=set()
    for a in html.fromstring(payload).xpath("//a[@href]"):
        url=urljoin(WORKBOOK_PAGE,a.get("href"))
        if urlsplit(url).hostname=="cbu.uz" and urlsplit(url).path.lower().endswith(".xlsx"):
            check_url(url)
            candidates.add(url)
    if len(candidates)!=1: raise ValueError("Expected one official 2026 bulletin workbook")
    return candidates.pop()

def read_workbook(payload):
    """Validate published H1 2026 table, with its observed columns and units."""
    wb=load_workbook(io.BytesIO(payload),read_only=True,data_only=True)
    try:
        sheet=wb["4.1.1"]
        rows=(row for row in sheet.iter_rows(min_col=1,max_col=4,values_only=True) if any(v is not None and str(v).strip() for v in row))
        header=[next(rows) for _ in range(7)]
        def norm(v): return " ".join(str(v or "").lower().split())
        if (norm(header[2][3])!="table 4.1.1" or
            norm(header[3][0])!="interbank deposit operations in national currency" or
            norm(header[4][0])!="period" or
            "balance of deposits" not in norm(header[4][3]) or "billions of uzs" not in norm(header[4][3]) or
            norm(header[5][1])!="volume, billions of uzs" or
            norm(header[5][2])!="weighted average interest rates, percent"):
            raise ValueError("Unexpected workbook table headings or units")
        result={}
        year=None
        for label,*values in rows:
            name=str(label).strip()
            if name in {str(y) for y in range(2020,2027)}:
                year=int(name);continue
            if name not in month_name[1:]:
                if any(v is not None for v in values) and label is None:
                    raise ValueError("Unlabelled workbook values")
                continue
            if year is None: raise ValueError("Month without year")
            key=f"{year}-{list(month_name).index(name):02d}-01"
            if key in result: raise ValueError("Duplicate workbook month")
            if any(v is None or isinstance(v,bool) for v in values):
                raise ValueError(f"Missing workbook values: {key}")
            cells=tuple(Decimal(str(v)) for v in values)
            if any(not v.is_finite() or v<0 for v in cells): raise ValueError("Invalid workbook cell")
            result[key]=cells
        expected={f"{y}-{m:02d}-01" for y in range(2020,2027) for m in range(1,7 if y==2026 else 13)}
        if set(result)!=expected: raise ValueError(f"Workbook coverage mismatch: {len(result)} months")
        return result
    finally: wb.close()

def workbook_audit(editions, rows):
    """Keep old printed data; identify only discrepancies beyond published rounding."""
    prior=defaultdict(list)
    for year,records in sorted(editions.items()):
        for month,values in records.items(): prior[month].append((year,values))
    matched=0
    conflicts=[]
    insert=[]
    for month,values in sorted(rows.items()):
        for i,name in enumerate(SERIES):
            v=values[i]
            if month not in prior:
                insert.append((month,name,v));continue
            disagreements=[]
            for edition,old in prior[month]:
                printed=old[i]
                half_unit=Decimal(1).scaleb(printed.as_tuple().exponent)/2
                if abs(v-printed)>half_unit+Decimal("0.000000001"):
                    disagreements.append({"edition":edition,"printed":str(printed)})
            if disagreements:
                conflicts.append({"period":month,"series":name,"workbook":str(v),"older":disagreements})
                insert.append((month,name,v))
            else: matched+=1
    return {"first":min(rows),"last":max(rows),"months":len(rows),"rounding_compatible_cells":matched,
            "conflict_cells":len(conflicts),"conflicts":conflicts,"new_months":len(set(rows)-set(prior))},insert

def import_bulletin_workbook(root,fetcher,editions):
    url=locate_workbook(fetcher.fetch(WORKBOOK_PAGE))
    payload=fetcher.fetch(url,10_000_000)
    rows=read_workbook(payload)
    audit,observations=workbook_audit(editions,rows)
    digest=hashlib.sha256(payload).hexdigest()
    source="bulletin_interbank_workbook_2026"
    path=Path(root)/"raw"/source/digest
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(payload)
    with connect(Path(root)/"observations.sqlite") as db:
        db.execute("INSERT OR IGNORE INTO source(id,url,definition) VALUES(?,?,?)",(source,url,"Table 4.1.1, new months and disputed overlap cells; compatible overlap remains in older editions"))
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES(?,?,?,?)",(source,digest,datetime.now(timezone.utc).isoformat(),str(path)))
        rid=db.execute("SELECT id FROM raw_file WHERE source_id=? AND sha256=?",(source,digest)).fetchone()[0]
        db.executemany("INSERT OR IGNORE INTO observation(source_id,period,series,value,raw_id) VALUES(?,?,?,?,?)",[(source,m,"monthly:"+n,str(v),rid) for m,n,v in observations])
    audit.update({"url":url,"sha256":digest,"comparison":"Half unit at older printed precision; material differences quarantined"})
    return rows,audit

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path("data"))
    p.add_argument("--pdf-dir",type=Path,default=Path("data/bulletins"))
    p.add_argument("--years",type=int,nargs="+",default=list(ARCHIVES),choices=list(ARCHIVES))
    p.add_argument("--workbook",action="store_true",help="Extend history with verified H1 2026 workbook")
    p.add_argument("--allow-workbook-unavailable",action="store_true",help="Allow only validated earlier PDFs if supplemental workbook fails")
    a=p.parse_args()
    a.pdf_dir.mkdir(parents=True,exist_ok=True)
    fetcher=None
    editions={}
    for year in sorted(set(a.years)):
        url,page=ARCHIVES[year]
        pdf=a.pdf_dir/f"bulletin-{year}.pdf"
        if not pdf.exists():
            if fetcher is None: fetcher=Fetcher()
            payload=fetcher.fetch(url)
            if not payload.startswith(b"%PDF-"): raise ValueError(f"{year}: expected PDF")
            pdf.write_bytes(payload)
        if page is None: page=find_page(pdf,year)
        ARCHIVES[year]=(url,page)
        editions[year]=import_bulletin(a.root,pdf,year)
        print(json.dumps({"edition":year,"page":page,"sha256":hashlib.sha256(pdf.read_bytes()).hexdigest(),"months":len(editions[year]),"first":min(editions[year]),"last":max(editions[year])}),flush=True)
    result=reconcile_editions(editions)
    if a.workbook:
        if fetcher is None: fetcher=Fetcher()
        try:
            rows,audit=import_bulletin_workbook(a.root,fetcher,editions)
        except (ValueError,ArithmeticError,URLError,TimeoutError,ConnectionError) as exc:
            if not a.allow_workbook_unavailable: raise
            result["workbook"]={"status":"unavailable","reason":str(exc),"page":WORKBOOK_PAGE}
        else:
            months=set(rows)|{m for records in editions.values() for m in records}
            expected={f"{y}-{m:02d}-01" for y in range(2017,2027) for m in range(1,7 if y==2026 else 13)}
            result.update({"first":min(months),"last":max(months),"distinct_months":len(months),
                           "distinct_cells":len(months)*len(SERIES),"missing_months":sorted(expected-months),
                           "workbook":audit})
    print(json.dumps(result),flush=True)
    if result["missing_months"]: raise ValueError("Unexpected history gaps")
    # Conflicts retained by edition, not silently resolved.
    (a.root/"history-audit.json").write_text(json.dumps(result,indent=2))

if __name__=="__main__": main()
