"""Check the new monthly workbook against independently published CBU data."""
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit
from lxml import html
from liquiditywatch.acquire import LISTS, check_url
from liquiditywatch.bulletin import parse as parse_pdf
from liquiditywatch.daily import parse, page_url
from liquiditywatch.history import (
    Fetcher, WORKBOOK_PAGE, locate_workbook, read_workbook, find_page, workbook_audit,
)
from liquiditywatch.reconcile import compare

BULLETIN_PAGE = "https://cbu.uz/en/statistics/buleten/3181406/"

def daily_comparison(monthly, daily):
    grouped=defaultdict(list)
    for day,row in daily.items():
        grouped[day[:7]+"-01"].append(row)
    results=[]
    for period,values in sorted(monthly.items()):
        if period<"2024-01-01":
            continue
        rows=grouped.get(period,[])
        numeric=[v for row in rows for v in row if v is not None]
        record={"month":period,"workbook_turnover_bn_uzs":str(values[0]),
                "daily_dates":len(rows),"blank_cells":sum(v is None for row in rows for v in row),
                "validated":False}
        if numeric:
            total=sum(numeric,Decimal(0))
            record.update({"daily_reported_sum_bn_uzs":str(total),**compare(total,values[0])})
        else:
            record.update({"daily_reported_sum_bn_uzs":None,"status":"unavailable"})
        results.append(record)
    return {"months":len(results),"status_counts":dict(Counter(r["status"] for r in results)),
            "results":results,
            "reason":"Reported cells only; blanks, missing dates and coverage differences unresolved. Rate and outstanding balance cannot be reconstructed from these daily volumes."}

def find_pdf(payload):
    candidates=set()
    for a in html.fromstring(payload).xpath("//a[@href]"):
        url=urljoin(BULLETIN_PAGE,a.get("href"))
        if urlsplit(url).hostname=="cbu.uz" and urlsplit(url).path.lower().endswith(".pdf"):
            check_url(url)
            candidates.add(url)
    if len(candidates)!=1:
        raise ValueError(f"Expected exactly one official September 2025 PDF, found {len(candidates)}")
    return candidates.pop()

def main():
    f=Fetcher()
    url=locate_workbook(f.fetch(WORKBOOK_PAGE))
    raw=f.fetch(url,10_000_000)
    workbook=read_workbook(raw)
    print(json.dumps({"workbook":url,"sha256":sha256(raw).hexdigest(),
                      "first":min(workbook),"last":max(workbook),"months":len(workbook)}),flush=True)
    daily_url=page_url("interbank_deposits")+f"?mode=excel&list_id={LISTS['interbank_deposits']}"
    daily_raw=f.fetch(daily_url)
    daily,issues=parse("interbank_deposits",daily_raw)
    print(json.dumps({"daily_url":daily_url,"sha256":sha256(daily_raw).hexdigest(),"issues":issues,
                      "comparison":daily_comparison(workbook,daily)}),flush=True)
    pdf_url=find_pdf(f.fetch(BULLETIN_PAGE))
    pdf_raw=f.fetch(pdf_url)
    if not pdf_raw.startswith(b"%PDF-"):
        raise ValueError("Expected PDF")
    with TemporaryDirectory() as work:
        pdf=Path(work)/"2025.pdf"
        pdf.write_bytes(pdf_raw)
        page=find_page(pdf,2025)
        text=subprocess.check_output(["pdftotext","-f",str(page),"-l",str(page),"-layout",str(pdf),"-"],text=True)
        old=parse_pdf(text,2025)
    audit,_=workbook_audit({2025:old},{k:v for k,v in workbook.items() if k in old})
    if len(old)!=21 or audit["rounding_compatible_cells"]+audit["conflict_cells"]!=63:
        raise ValueError("Incomplete 2025 bulletin overlap")
    print(json.dumps({"pdf":pdf_url,"page":page,"sha256":sha256(pdf_raw).hexdigest(),"comparison":audit}),flush=True)

if __name__=="__main__":
    main()
