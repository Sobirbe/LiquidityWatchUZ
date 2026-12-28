"""Audit 50 observations from three historical page strata per daily source."""
import argparse
import json
from pathlib import Path
import random
from datetime import date
from liquiditywatch.daily import SOURCES, LISTS, page_url, parse, import_export, audit_display
from liquiditywatch.history import Fetcher

def sample_pages(total_rows,page_size,seed=20261220):
    # Use full interior pages, with a margin for quarantined/duplicate rows.
    n=total_rows//page_size
    if n<12: raise ValueError("Insufficient history for three disjoint strata")
    rng=random.Random(seed)
    return [rng.randint(lo,hi) for lo,hi in [(2,n//3),(n//3+1,2*n//3),(2*n//3+1,n-1)]]

def verify(root):
    fetcher=Fetcher()
    total=0
    for source in SOURCES:
        base=page_url(source)
        payload=fetcher.fetch(base+f"?mode=excel&list_id={LISTS[source]}")
        summary=import_export(root,source,payload)
        latest=fetcher.fetch(base)
        latest_rows,_=parse(source,latest)
        page_size=len(latest_rows)
        export,_=parse(source,payload)
        counts=(4,4,5) if source in ("uzonia","aggregate_liquidity") else (4,4,4)
        visited=set(latest_rows)
        for page,count in zip(sample_pages(len(export),page_size),counts):
            url=base+f"?lists_list_elements_{LISTS[source]}=page-{page}"
            display=fetcher.fetch(url)
            rows,_=parse(source,display)
            if visited.intersection(rows):
                raise ValueError(f"Unexpected overlapping display pages: {source} page {page}")
            visited.update(rows)
            matched=audit_display(root,source,display,payload,count)
            total+=matched
            print(json.dumps({"source":source,"page":page,"first":min(rows),"last":max(rows),"matches":matched}),flush=True)
    if total!=50: raise ValueError(f"Expected 50, found {total}")
    print(json.dumps({"historical_sample_matches":total}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path("data"))
    try:
        verify(p.parse_args().root)
    except Exception as exc:
        # Audit sample only: cbu.uz transport failure is explicit
        # source_unavailable, not a failed workflow; validation breaks
        # still fail loudly.
        from liquiditywatch.bulletin_discovery import is_source_unavailable
        if not is_source_unavailable(exc): raise
        print(json.dumps({"status":"source_unavailable",
                          "error_type":type(exc).__name__}),flush=True)
