"""Official CPI (year-on-year) from the National Statistics Committee SIAT.

Table 4689: dynamics of the consumer price index, COICOP-2018, against the
corresponding month of the previous year.  The cumulative-index row is the
headline; values are index points (107.0 = +7.0% year on year), never
relabelled as a monthly rate.  Exact-host HTTPS only, robots honoured,
bounded size; failure preserves the verified baseline in the release build.
"""
import hashlib
import json
import re
import time
from datetime import date
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

from liquiditywatch.acquire import check_url, retry_delay

TABLE_ID = 4689
META_URL = f"https://api.siat.stat.uz/sdmx/{TABLE_ID}/table/download/?download_format=json"
PAGE_URL = f"https://siat.stat.uz/data/{TABLE_ID}/"
AGENT = "LiquidityWatchUZ (https://github.com/Sobirbe/LiquidityWatchUZ)"
HOST = "api.siat.stat.uz"


class _Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl, host=HOST)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class SiatFetcher:
    """Exact-host fetcher for api.siat.stat.uz; robots first."""

    def __init__(self, opener=None, sleep=time.sleep):
        self.opener = opener or build_opener(_Redirect())
        self.sleep = sleep
        self.robots = RobotFileParser()
        payload = self._open(f"https://{HOST}/robots.txt", 1_000_000)
        self.robots.parse(payload.decode("utf-8", "replace").splitlines())

    def _open(self, url, limit):
        check_url(url, host=HOST)
        last = None
        for attempt in range(4):
            try:
                with self.opener.open(Request(url, headers={"User-Agent": AGENT}),
                                      timeout=60) as response:
                    check_url(response.geturl(), host=HOST)
                    payload = response.read(limit + 1)
                if len(payload) > limit:
                    raise ValueError("Response exceeds size limit")
                return payload
            except HTTPError as exc:
                if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                    raise
                last = exc
            except (URLError, TimeoutError, ConnectionError) as exc:
                last = exc
            if attempt < 3:
                self.sleep(retry_delay(attempt, last, base=3.0))
        raise last

    def fetch(self, url, limit=5_000_000):
        check_url(url, host=HOST)
        if not self.robots.can_fetch(AGENT, url):
            raise PermissionError("SIAT robots.txt disallows source")
        payload = self._open(url, limit)
        if not payload:
            raise ValueError("Empty response")
        return payload


def parse_cpi(payload, source_url, today=None):
    today = today or date.today()
    document = json.loads(payload.decode("utf-8"))
    if not isinstance(document, list) or len(document) != 1:
        raise ValueError("Unexpected SIAT CPI document shape")
    rows = document[0].get("data") or []
    headline = [r for r in rows if str(r.get("Code")) == "1"
                and r.get("Klassifikator_en") == "Cumulative index"]
    if len(headline) != 1:
        raise ValueError("SIAT CPI cumulative-index row not uniquely identified")
    points = []
    for key, value in headline[0].items():
        match = re.fullmatch(r"(\d{4})-M(\d{2})", key)
        if not match:
            continue
        if not isinstance(value, (int, float)) or not 50 < value < 200:
            raise ValueError(f"Implausible CPI index {key}={value!r}")
        points.append((f"{match.group(1)}-{match.group(2)}", float(value)))
    points.sort()
    if len(points) < 24:
        raise ValueError("CPI history too short")
    months = [p[0] for p in points]
    expected = []
    year, month = int(months[0][:4]), int(months[0][5:])
    while len(expected) < len(months):
        expected.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            year, month = year + 1, 1
    if months != expected:
        raise ValueError("CPI months are not contiguous")
    if months[-1] > f"{today.year:04d}-{today.month:02d}":
        raise ValueError("CPI month is in the future")
    return {"status": "validated", "source_url": source_url, "page_url": PAGE_URL,
            "table_id": TABLE_ID, "classification": "COICOP-2018",
            "unit": "index, corresponding month of previous year = 100",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "first": months[0], "last": months[-1],
            "observations": len(points),
            "rows": [{"month": m, "index_yoy": v,
                      "inflation_yoy_percent": round(v - 100, 4)}
                     for m, v in points]}


def fetch_cpi(fetcher=None):
    fetcher = fetcher or SiatFetcher()
    meta = json.loads(fetcher.fetch(META_URL, 1_000_000).decode("utf-8"))
    url = meta.get("file")
    check_url(url, host=HOST)
    return parse_cpi(fetcher.fetch(url, 5_000_000), url)
