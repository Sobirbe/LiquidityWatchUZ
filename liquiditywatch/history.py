"""Backfill the CBU annual bulletin series without publishing raw data."""
import argparse
from collections import defaultdict
from decimal import Decimal
import hashlib
import io
import re
from calendar import month_name
from datetime import date, datetime, timezone
from liquiditywatch.db import connect
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
import http.client
from urllib.robotparser import RobotFileParser
from liquiditywatch.acquire import SafeRedirect, check_url, retry_delay, validate_payload_type
from liquiditywatch.bulletin import ARCHIVES, import_bulletin, SERIES, parse
from liquiditywatch.history_reconcile import reconcile_import
from liquiditywatch.bulletin_discovery import (
    STATISTICS_PAGE, discover_editions, latest_editions, select_validated_workbook,
    workbook_candidates,
)
from liquiditywatch.source_store import store_immutable

ARCHIVES.update({
    2020: ("https://cbu.uz/upload/medialibrary/de1/Statistical-bulletin-of-the-Central-bank-_-January_December-2020.pdf", None),
    2021: ("https://cbu.uz/upload/medialibrary/565/Statistical-bulletin-of-the-Central-bank-2021.pdf", None),
    2022: ("https://cbu.uz/upload/medialibrary/80a/kmj1oboj5b95pwh8bpso8a1zr07j8jxa/Statistical-bulletin-of-CBU-_-2022.pdf", None),
    2023: ("https://cbu.uz/upload/medialibrary/6c5/r4mfaursxaesmariup8yewg1calb1c7v/Statistical-bulletin-of-CBU-_-2023.pdf", None),
})

AGENT = "LiquidityWatchUZ (https://github.com/Sobirbe/LiquidityWatchUZ)"

class Fetcher:
    """Official-host fetcher: robots first, bounded size, jittered backoff."""
    def __init__(self, opener=None, sleep=time.sleep):
        self.opener=opener or build_opener(SafeRedirect())
        self.sleep=sleep
        self.robots=RobotFileParser()
        payload=self._open("https://cbu.uz/robots.txt",1_000_000,30)
        self.robots.parse(payload.decode("utf-8","replace").splitlines())
    def _open(self,url,limit,timeout):
        check_url(url)
        last=None
        for attempt in range(4):
            try:
                with self.opener.open(Request(url,headers={"User-Agent":AGENT}),timeout=timeout) as r:
                    check_url(r.geturl())
                    payload=r.read(limit+1)
                if len(payload)>limit: raise ValueError("Response exceeds size limit")
                return payload
            except HTTPError as exc:
                if exc.code not in (408,425,429,500,502,503,504): raise
                last=exc
            except (URLError,TimeoutError,ConnectionError,
                    http.client.RemoteDisconnected,
                    http.client.IncompleteRead) as exc:
                last=exc
            if attempt<3: self.sleep(retry_delay(attempt,last,base=3.0))
        raise last
    def fetch(self,url,limit=50_000_000):
        check_url(url)
        if not self.robots.can_fetch(AGENT,url):
            raise PermissionError("CBU robots.txt disallows source")
        payload=self._open(url,limit,90)
        if not payload: raise ValueError("Empty response")
        path=url.split("?",1)[0].lower()
        if path.endswith(".xlsx"): validate_payload_type(payload,"xlsx")
        elif path.endswith(".pdf"): validate_payload_type(payload,"pdf")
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


def locate_workbook(payload,page_url=STATISTICS_PAGE):
    """Legacy helper: return the sole XLSX link on an edition page.

    Production ingestion uses bulletin_discovery.select_validated_workbook,
    which validates every candidate instead of assuming uniqueness.
    """
    candidates=workbook_candidates(payload,page_url)
    if len(candidates)!=1:
        raise ValueError(f"Expected one official bulletin workbook, found {len(candidates)}")
    return candidates[0]

def _workbook_year(value):
    if isinstance(value,bool):
        return None
    if isinstance(value,int) and 1900<=value<=2100:
        return value
    if isinstance(value,float) and value.is_integer() and 1900<=value<=2100:
        return int(value)
    text=str(value or "").strip()
    return int(text) if re.fullmatch(r"(?:19|20|21)\d{2}",text) else None

def read_workbook(payload,expected_end=None,today=None):
    """Validate table 4.1.1 for any annual or interim bulletin edition.

    Coverage is publication-aware rather than tied to a known year: rows must
    form complete January-starting years through the final reporting month,
    with no gaps, duplicates, missing cells or future-dated months.  When the
    edition page names a reporting period, the workbook must end there.
    """
    today=today or date.today()
    from openpyxl import load_workbook
    wb=load_workbook(io.BytesIO(payload),read_only=True,data_only=True)
    try:
        if "4.1.1" not in wb.sheetnames:
            raise ValueError("Workbook has no table 4.1.1 sheet")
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
        month_numbers={name.lower():number for number,name in enumerate(month_name) if name}
        for label,*values in rows:
            parsed_year=_workbook_year(label)
            if parsed_year is not None:
                if year is not None and parsed_year!=year+1:
                    raise ValueError("Workbook years are not consecutive")
                year=parsed_year;continue
            name=str(label or "").strip().lower()
            if name not in month_numbers:
                if any(v is not None for v in values) and label is None:
                    raise ValueError("Unlabelled workbook values")
                continue
            if year is None: raise ValueError("Month without year")
            key=f"{year}-{month_numbers[name]:02d}-01"
            if key in result: raise ValueError("Duplicate workbook month")
            if any(v is None or isinstance(v,bool) or not isinstance(v,(int,float,Decimal)) for v in values):
                raise ValueError(f"Missing or non-numeric workbook values: {key}")
            cells=tuple(Decimal(str(v)) for v in values)
            if any(not v.is_finite() or v<0 for v in cells): raise ValueError("Invalid workbook cell")
            result[key]=cells
        if not result: raise ValueError("Workbook table 4.1.1 has no monthly rows")
        first=date.fromisoformat(min(result));last=date.fromisoformat(max(result))
        expected={f"{y}-{m:02d}-01" for y in range(first.year,last.year+1)
                  for m in range(1,13) if first<=date(y,m,1)<=last}
        if first.month!=1 or set(result)!=expected:
            raise ValueError(f"Workbook coverage is not complete January-starting years: {min(result)} to {max(result)}")
        if last>date(today.year,today.month,1):
            raise ValueError(f"Workbook contains future reporting month: {last.isoformat()}")
        if expected_end is not None and last!=expected_end:
            raise ValueError(f"Workbook ends {last.isoformat()}, edition reports {expected_end.isoformat()}")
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

def import_bulletin_workbook(root,fetcher,editions,today=None):
    discovery=discover_editions(fetcher)
    selected=select_validated_workbook(
        latest_editions(discovery,today=today),fetcher,
        lambda payload,expected_end,when: read_workbook(payload,expected_end=expected_end,today=when),
        today=today,
    )
    rows=selected.rows
    audit,observations=workbook_audit(editions,rows)
    digest=selected.sha256
    source=f"bulletin_interbank_workbook_{selected.edition.reporting_end:%Y_%m}"
    path=Path(root)/"raw"/source/digest
    path.parent.mkdir(parents=True,exist_ok=True)
    store_immutable(path,selected.payload,digest)
    retrieved_at=datetime.now(timezone.utc).isoformat()
    # One transaction: failed reconciliation preserves the verified dataset.
    # All workbook cells are recorded for provenance; reconciliation decides
    # which become current (rounding-compatible print values stay current).
    with connect(Path(root)/"observations.sqlite") as db:
        db.execute("""INSERT INTO source(id,url,definition) VALUES(?,?,?)
                      ON CONFLICT(id) DO UPDATE SET url=excluded.url,definition=excluded.definition""",
                   (source,selected.url,"Table 4.1.1 monthly deposits; revision-preserving reconciliation, rounding-compatible overlap remains in older editions"))
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES(?,?,?,?)",(source,digest,retrieved_at,str(path)))
        rid=db.execute("SELECT id FROM raw_file WHERE source_id=? AND sha256=?",(source,digest)).fetchone()[0]
        cells=[(m,"monthly:"+n,v) for m,values in sorted(rows.items()) for n,v in zip(SERIES,values)]
        db.executemany("INSERT OR IGNORE INTO observation(source_id,period,series,value,raw_id) VALUES(?,?,?,?,?)",[(source,m,n,str(v),rid) for m,n,v in cells])
        audit["reconciliation"]=reconcile_import(
            db,source_id=source,raw_id=rid,source_url=selected.url,
            source_sha256=digest,retrieved_at=retrieved_at,
            reporting_end=selected.edition.reporting_end.isoformat(),cells=cells)
    audit.update(selected.audit)
    audit.update({"comparison":"Half unit at older printed precision; material differences quarantined",
                  "listing_quarantined":list(discovery.quarantined),
                  "discovered_editions":len(discovery.editions)})
    return rows,audit

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path("data"))
    p.add_argument("--pdf-dir",type=Path,default=Path("data/bulletins"))
    p.add_argument("--years",type=int,nargs="+",default=list(ARCHIVES),choices=list(ARCHIVES))
    p.add_argument("--workbook",action="store_true",help="Extend history with the latest discovered and validated bulletin workbook")
    p.add_argument("--allow-workbook-unavailable",action="store_true",help="Allow only validated earlier PDFs if supplemental workbook fails")
    p.add_argument("--fail-on-transport",action="store_true",help="Exit 75 on cbu.uz transport failure (release build); default is a clean source_unavailable exit for audit runs")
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
            result["workbook"]={"status":"unavailable","reason":str(exc),"page":STATISTICS_PAGE}
        else:
            months=set(rows)|{m for records in editions.values() for m in records}
            first=date.fromisoformat(min(months));last=date.fromisoformat(max(months))
            expected={f"{y}-{m:02d}-01" for y in range(first.year,last.year+1)
                      for m in range(1,13) if first<=date(y,m,1)<=last}
            result.update({"first":min(months),"last":max(months),"distinct_months":len(months),
                           "distinct_cells":len(months)*len(SERIES),"missing_months":sorted(expected-months),
                           "workbook":audit})
    print(json.dumps(result),flush=True)
    if result["missing_months"]: raise ValueError("Unexpected history gaps")
    # Conflicts retained by edition, not silently resolved.
    (a.root/"history-audit.json").write_text(json.dumps(result,indent=2))

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        # Exit 75 (EX_TEMPFAIL) tells the release build this was a cbu.uz
        # transport failure, so it may rebuild from the last verified
        # snapshot; validation/code breaks keep exit 1 and fail loudly.
        from liquiditywatch.bulletin_discovery import is_source_unavailable
        if is_source_unavailable(exc):
            print(json.dumps({"status":"source_unavailable",
                              "error_type":type(exc).__name__}),flush=True)
            raise SystemExit(75 if "--fail-on-transport" in sys.argv else 0)
        raise
