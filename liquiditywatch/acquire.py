"""Download approved CBU exports into a private, content-addressed archive.

Download boundary (B29/B32): only exact official HTTPS hosts, every redirect
and the final URL re-validated, bounded response size, payload-type checks,
and bounded exponential backoff with jitter honouring ``Retry-After``.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import os
from pathlib import Path
import random
import time
from urllib.error import HTTPError, URLError
import http.client
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser
import zipfile

from liquiditywatch.db import connect
from liquiditywatch.source_store import store_immutable

LISTS = {"uzonia": 874, "interbank_deposits": 908,
         "interbank_repo": 909, "aggregate_liquidity": 910}
RETRYABLE_HTTP = {408, 425, 429, 500, 502, 503, 504}
MAX_RETRY_DELAY = 120.0


def check_url(url, host="cbu.uz"):
    """Accept only an exact official HTTPS host; reject SSRF lookalikes."""
    if not isinstance(url, str) or not url or len(url) > 4096:
        raise ValueError("Only official HTTPS CBU URLs are accepted")
    if any(ord(char) <= 32 or ord(char) == 127 for char in url) or "\\" in url:
        raise ValueError("Only official HTTPS CBU URLs are accepted")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise ValueError("Only official HTTPS CBU URLs are accepted") from exc
    if (parts.scheme != "https" or parts.hostname != host or parts.username
            or parts.password or port not in (None, 443) or parts.fragment):
        raise ValueError("Only official HTTPS CBU URLs are accepted")
    return url


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def retry_delay(attempt, error=None, rng=None, base=5.0):
    """Exponential delay with full jitter; Retry-After is honoured, capped."""
    retry_after = None
    headers = getattr(error, "headers", None) or getattr(error, "hdrs", None)
    if headers is not None:
        try:
            retry_after = float(headers.get("Retry-After"))
        except (AttributeError, TypeError, ValueError):
            retry_after = None
    if retry_after is not None and retry_after >= 0:
        return min(retry_after, MAX_RETRY_DELAY)
    ceiling = min(base * (2 ** attempt), MAX_RETRY_DELAY)
    return (rng or random).uniform(0, ceiling)


def fetch(opener, request, timeout, limit=50_000_000, attempts=4,
          sleep=time.sleep, rng=None):
    """Fetch at most ``limit`` bytes with bounded retries.

    Oversized bodies raise immediately (never truncated into a plausible
    partial table); the final URL after redirects is re-validated even if a
    custom opener bypassed :class:`SafeRedirect`.
    """
    if limit <= 0 or attempts <= 0:
        raise ValueError("Fetch limit and attempts must be positive")
    check_url(request.full_url)
    last = None
    for attempt in range(attempts):
        try:
            with opener.open(request, timeout=timeout) as response:
                check_url(response.geturl())
                declared = response.headers.get("Content-Length")
                if declared is not None:
                    try:
                        if int(declared) > limit:
                            raise ValueError("Response exceeds size limit")
                    except ValueError as exc:
                        if "size limit" in str(exc):
                            raise
                payload = response.read(limit + 1)
            if len(payload) > limit:
                raise ValueError("Response exceeds size limit")
            return payload
        except HTTPError as error:
            if error.code not in RETRYABLE_HTTP:
                raise
            last = error
        except (URLError, TimeoutError, ConnectionError,
                http.client.RemoteDisconnected,
                http.client.IncompleteRead) as error:
            last = error
        if attempt + 1 < attempts:
            sleep(retry_delay(attempt, last, rng=rng))
    raise last


def validate_payload_type(payload, kind):
    """Reject HTML-as-workbook and other type substitutions before parsing."""
    if not isinstance(payload, (bytes, bytearray)) or not payload:
        raise ValueError(f"Empty {kind} payload")
    payload = bytes(payload)
    if kind == "xlsx":
        if not payload.startswith(b"PK\x03\x04"):
            raise ValueError("Workbook candidate is not an XLSX ZIP file")
        try:
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                names = set(archive.namelist())
        except zipfile.BadZipFile as exc:
            raise ValueError("Workbook candidate is a truncated/corrupt XLSX ZIP") from exc
        if "[Content_Types].xml" not in names or not any(
                name.startswith("xl/worksheets/") for name in names):
            raise ValueError("ZIP payload is not an XLSX workbook")
    elif kind == "pdf":
        if not payload.startswith(b"%PDF-"):
            raise ValueError("PDF candidate does not start with %PDF-")
    elif kind == "html":
        head = payload[:8192].lower()
        if b"<html" not in head and b"<table" not in head and b"<!doctype" not in head:
            raise ValueError("HTML candidate contains no HTML/table markup")
    elif kind == "json":
        import json
        try:
            json.loads(payload)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("JSON candidate does not parse") from exc
    else:
        raise ValueError(f"Unknown payload kind: {kind}")
    return payload


def acquire(source, page, root, contact):
    check_url(page)
    url = page + ("&" if "?" in page else "?") + f"mode=excel&list_id={LISTS[source]}"
    agent = f"LiquidityWatchUZ ({contact})"
    opener = build_opener(SafeRedirect())
    robots = RobotFileParser()
    robots.parse(fetch(opener, Request("https://cbu.uz/robots.txt",
                                       headers={"User-Agent": agent}),
                       30, 1_000_000).decode("utf-8", "replace").splitlines())
    if not robots.can_fetch(agent, url):
        raise PermissionError("robots.txt disallows export")
    time.sleep(3)
    payload = fetch(opener, Request(url, headers={"User-Agent": agent}), 60)
    if not payload:
        raise ValueError("Empty response")
    validate_payload_type(payload, "html")  # CBU "excel" exports are HTML tables
    digest = hashlib.sha256(payload).hexdigest()
    root = Path(root)
    path = root / "raw" / source / digest
    path.parent.mkdir(parents=True, exist_ok=True)
    store_immutable(path, payload, digest)
    with connect(root / "observations.sqlite") as db:
        db.execute("INSERT OR IGNORE INTO source(id,url) VALUES (?,?)", (source, url))
        db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) VALUES (?,?,?,?)",
                   (source, digest, datetime.now(timezone.utc).isoformat(), str(path)))
    return digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=LISTS)
    parser.add_argument("page", help="Independently verified CBU source page URL")
    parser.add_argument("--root", default="data")
    args = parser.parse_args()
    contact = os.environ.get("CBU_CONTACT")
    if not contact:
        parser.error("Set CBU_CONTACT to an authorized contact address")
    print(acquire(args.source, args.page, args.root, contact))


if __name__ == "__main__":
    main()
