"""Locate official workbook and inspect its structure before enabling ingestion."""
import hashlib
import io
import json
from urllib.parse import urljoin,urlsplit
from lxml import html
from openpyxl import load_workbook
from liquiditywatch.history import Fetcher
from liquiditywatch.acquire import check_url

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

def main():
    f=Fetcher()
    url=locate(f.fetch(PAGE))
    payload=f.fetch(url,2_000_000)
    print(json.dumps({"official_workbook":url,"sha256":hashlib.sha256(payload).hexdigest()}),flush=True)
    wb=load_workbook(io.BytesIO(payload),read_only=True,data_only=True)
    for sheet in wb:
        sample=[]
        for row in sheet.iter_rows(min_row=1,max_row=min(sheet.max_row or 10,10),max_col=min(sheet.max_column or 10,10),values_only=True):
            if any(v is not None for v in row):
                sample.append([str(v)[:100] if v is not None else None for v in row])
            if len(sample)>=4: break
        print(json.dumps({"sheet":sheet.title,"rows":sheet.max_row,"columns":sheet.max_column,"schema_sample":sample},ensure_ascii=False),flush=True)
    wb.close()

if __name__=="__main__": main()
