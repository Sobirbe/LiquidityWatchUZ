"""Source-linked quarterly concentration indicators; not a counterparty network."""
import csv
from decimal import Decimal
from pathlib import Path
import re
from urllib.parse import urlsplit

def load_concentration(path=None):
    path=Path(path) if path else Path(__file__).resolve().parent.parent/"docs"/"concentration.csv"
    with path.open(newline="") as f:
        rows=list(csv.DictReader(f))
    seen=set()
    out=[]
    for r in rows:
        q=r["quarter"]
        if not re.fullmatch(r"20\d{2}-Q[1-4]",q) or q in seen:
            raise ValueError("Invalid or duplicate concentration quarter")
        seen.add(q)
        url=urlsplit(r["source"])
        if url.scheme!="https" or url.hostname!="cbu.uz" or not url.fragment.startswith("page="):
            raise ValueError("Concentration requires official page-specific citation")
        values={}
        for k in ("borrow_top3","lend_top3"):
            v=Decimal(r[k])
            if not v.is_finite() or not 0<=v<=100: raise ValueError("Invalid share")
            values[k]=float(v)
        out.append({"quarter":q,**values,"source":r["source"]})
    return sorted(out,key=lambda x:x["quarter"])
