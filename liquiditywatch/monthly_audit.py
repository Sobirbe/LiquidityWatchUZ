"""Check the new monthly workbook against independently published CBU data."""
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from liquiditywatch.acquire import LISTS
from liquiditywatch.bulletin import parse as parse_pdf
from liquiditywatch.daily import parse, page_url
from liquiditywatch.history import Fetcher, read_workbook, find_page, workbook_audit
from liquiditywatch.bulletin_discovery import (
    discover_editions, latest_editions, parse_detail_files, select_validated_workbook,
)
from liquiditywatch.reconcile import compare

REFERENCE_REPORTING_END = "2025-09-01"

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

def find_pdf(payload,page_url):
    files,quarantined=parse_detail_files(payload,page_url)
    if len(files["pdf"])!=1:
        raise ValueError(f"Expected exactly one official reference PDF, found {len(files['pdf'])}; quarantined={quarantined!r}")
    return files["pdf"][0]

def main():
    f=Fetcher()
    discovery=discover_editions(f)
    selected=select_validated_workbook(
        latest_editions(discovery),f,
        lambda payload,expected_end,today: read_workbook(payload,expected_end=expected_end,today=today),
    )
    workbook=selected.rows
    print(json.dumps({"workbook":selected.url,"sha256":selected.sha256,
                      "edition":selected.audit,"first":min(workbook),"last":max(workbook),
                      "months":len(workbook)}),flush=True)
    daily_url=page_url("interbank_deposits")+f"?mode=excel&list_id={LISTS['interbank_deposits']}"
    daily_raw=f.fetch(daily_url)
    daily,issues=parse("interbank_deposits",daily_raw)
    print(json.dumps({"daily_url":daily_url,"sha256":sha256(daily_raw).hexdigest(),"issues":issues,
                      "comparison":daily_comparison(workbook,daily)}),flush=True)
    reference=[e for e in discovery.editions if e.reporting_end.isoformat()==REFERENCE_REPORTING_END]
    if len(reference)!=1:
        raise ValueError(f"Expected one September 2025 reference edition, found {len(reference)}")
    pdf_url=find_pdf(f.fetch(reference[0].page_url),reference[0].page_url)
    pdf_raw=f.fetch(pdf_url)
    if not pdf_raw.startswith(b"%PDF-"):
        raise ValueError("Expected PDF")
    with TemporaryDirectory() as work:
        pdf=Path(work)/"2025.pdf"
        pdf.write_bytes(pdf_raw)
        page=find_page(pdf,2025)
        text=subprocess.check_output(["pdftotext","-f",str(page),"-l",str(page),"-layout",str(pdf),"-"],text=True)
        old=parse_pdf(text,2025)
    overlap={k:v for k,v in workbook.items() if k in old}
    if len(old)!=21:
        raise ValueError("Incomplete September 2025 reference bulletin")
    if overlap:
        audit,_=workbook_audit({2025:old},overlap)
        if audit["rounding_compatible_cells"]+audit["conflict_cells"]!=len(overlap)*3:
            raise ValueError("Incomplete 2025 bulletin overlap")
    else:
        audit={"status":"unavailable","reason":"Latest workbook no longer overlaps September 2025 reference edition"}
    print(json.dumps({"pdf":pdf_url,"page":page,"sha256":sha256(pdf_raw).hexdigest(),"comparison":audit}),flush=True)

if __name__=="__main__":
    main()
