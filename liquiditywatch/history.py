"""Backfill the CBU annual bulletin series without publishing raw data."""
import argparse
from collections import defaultdict
from decimal import Decimal
import hashlib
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
    2024: ("https://cbu.uz/upload/medialibrary/694/14tpl8i53ivrusnr8u4hgd1xkpkfwpxt/Statistical-bulleten-2024_december.pdf", None),
    2025: ("https://cbu.uz/upload/medialibrary/8ec/hjtnu897m10pkwxj123r51xj6v20r4i3/Statistical-bulletin-of-CB-_-September-2025.pdf", None),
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

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path("data"))
    p.add_argument("--pdf-dir",type=Path,default=Path("data/bulletins"))
    p.add_argument("--years",type=int,nargs="+",default=list(ARCHIVES),choices=list(ARCHIVES))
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
    print(json.dumps(result),flush=True)
    if result["missing_months"]: raise ValueError("Unexpected history gaps")
    # Conflicts retained by edition, not silently resolved.
    (a.root/"history-audit.json").write_text(json.dumps(result,indent=2))

if __name__=="__main__": main()
