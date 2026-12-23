"""Download approved CBU exports into a private, content-addressed archive."""
import argparse
import hashlib
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError, URLError
from urllib.robotparser import RobotFileParser
from liquiditywatch.db import connect

LISTS = {"uzonia":874, "interbank_deposits":908, "interbank_repo":909, "aggregate_liquidity":910}

def check_url(url):
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname != "cbu.uz" or p.username or p.password or p.port not in (None,443):
        raise ValueError("Only official HTTPS CBU URLs are accepted")

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(opener, request, timeout, limit=50_000_001, attempts=4):
    """Fetch with retries: one transient failure must not fail the audit."""
    for attempt in range(attempts):
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.read(limit)
        except HTTPError as error:
            if error.code < 500 and error.code != 429:
                raise
            last = error
        except (URLError, TimeoutError, ConnectionError) as error:
            last = error
        if attempt + 1 < attempts:
            time.sleep(5 * (attempt + 1))
    raise last


def acquire(source, page, root, contact):
    check_url(page)
    url = page + ("&" if "?" in page else "?") + f"mode=excel&list_id={LISTS[source]}"
    agent = f"LiquidityWatchUZ ({contact})"
    opener = build_opener(SafeRedirect())
    robots = RobotFileParser()
    robots.parse(fetch(opener, Request("https://cbu.uz/robots.txt", headers={"User-Agent":agent}), 30, 1000000).decode("utf-8").splitlines())
    if not robots.can_fetch(agent,url):
        raise PermissionError("robots.txt disallows export")
    time.sleep(3)
    payload = fetch(opener, Request(url, headers={"User-Agent":agent}), 60)
    if not payload or len(payload)>50_000_000:
        raise ValueError("Empty or oversized response")
    digest = hashlib.sha256(payload).hexdigest()
    root = Path(root)
    path = root / "raw" / source / digest
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        temp = path.with_suffix(".tmp")
        temp.write_bytes(payload)
        temp.replace(path)
    with connect(root / "observations.sqlite") as db:
        db.execute("INSERT OR IGNORE INTO source(id,url) VALUES (?,?)",(source,url))
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES (?,?,?,?)",(source,digest,datetime.now(timezone.utc).isoformat(),str(path)))
    return digest

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source",choices=LISTS)
    parser.add_argument("page",help="Independently verified CBU source page URL")
    parser.add_argument("--root",default="data")
    args = parser.parse_args()
    contact = os.environ.get("CBU_CONTACT")
    if not contact:
        parser.error("Set CBU_CONTACT to an authorized contact address")
    print(acquire(args.source,args.page,args.root,contact))

if __name__ == "__main__":
    main()
