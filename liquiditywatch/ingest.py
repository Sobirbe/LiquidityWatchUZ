"""Import reviewed historical extracts, without frequency conversion."""
import csv
import hashlib
import io
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from liquiditywatch.db import connect
from liquiditywatch.source_store import store_immutable

def ingest(root, source, url, filename, frequency, unit):
    if frequency not in ("daily", "monthly", "quarterly", "annual"):
        raise ValueError("Unsupported frequency")
    root = Path(root)
    payload = Path(filename).read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    rows = {}
    for row in csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))):
        period = date.fromisoformat(row["period"])
        if frequency == "monthly" and period.day != 1:
            raise ValueError("Monthly periods must start on day one")
        if frequency == "quarterly" and (period.day != 1 or period.month not in (1,4,7,10)):
            raise ValueError("Invalid quarter start")
        if frequency == "annual" and (period.day,period.month) != (1,1):
            raise ValueError("Invalid annual period")
        series = row["series"].strip()
        if not series:
            raise ValueError("Missing series")
        value = Decimal(row["value"])
        if not value.is_finite():
            raise ValueError("Non-finite observation")
        key = (period.isoformat(), frequency + ":" + series)
        if key in rows and rows[key] != value:
            raise ValueError("Conflicting duplicate: " + str(key))
        rows[key] = value
    if not rows:
        raise ValueError("No observations")
    archive = root / "reviewed" / digest
    archive.parent.mkdir(parents=True, exist_ok=True)
    store_immutable(archive,payload,digest)
    with connect(root / "observations.sqlite") as db:
        db.execute("INSERT OR IGNORE INTO source(id,url,unit,definition) VALUES (?,?,?,?)",(source,url,unit,"Reviewed historical extract"))
        existing = db.execute("SELECT url,unit FROM source WHERE id=?",(source,)).fetchone()
        if existing != (url,unit):
            raise ValueError("Source metadata conflict")
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES (?,?,?,?)",(source,digest,datetime.now(timezone.utc).isoformat(),str(archive)))
        raw_id = db.execute("SELECT id FROM raw_file WHERE source_id=? AND sha256=?",(source,digest)).fetchone()[0]
        db.executemany("INSERT OR IGNORE INTO observation(source_id,period,series,value,raw_id) VALUES (?,?,?,?,?)",[(source,p,s,str(v),raw_id) for (p,s),v in rows.items()])
    return len(rows)
