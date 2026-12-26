"""CBU monthly monetary-statistics tables (dks), discovered dynamically.

The statistical bulletin is quarterly-or-slower (H1 2026 latest, Q3 absent
2026-12-26); monthly monetary aggregates are published as individual XLSX
tables with full history.  Discovery parses the official index and detail
pages; no URL is hardcoded beyond the index.
"""
import hashlib
import io
import re
from datetime import date, datetime

INDEX_URL = "https://cbu.uz/en/statistics/dks/"
TITLE = "Monetary aggregates"


def discover_aggregates_url(index_html):
    text = index_html.decode("utf-8", "replace") if isinstance(index_html, bytes) else index_html
    for match in re.finditer(
            r'href="(/en/statistics/dks/\d+/)"[^>]*>\s*<div class="link_box__title">([^<]+)</div>',
            text):
        if match.group(2).strip() == TITLE:
            return "https://cbu.uz" + match.group(1)
    raise ValueError("Monetary aggregates table not found on CBU index")


def xlsx_url(detail_html):
    text = detail_html.decode("utf-8", "replace") if isinstance(detail_html, bytes) else detail_html
    match = re.search(r'href="(/upload/[^"]+\.xlsx)"', text)
    if not match:
        raise ValueError("No XLSX link on monetary aggregates detail page")
    return "https://cbu.uz" + match.group(1)


def parse_aggregates(payload, source_url, today=None):
    import openpyxl
    today = today or date.today()
    workbook = openpyxl.load_workbook(io.BytesIO(payload), data_only=True,
                                      read_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    rows = []
    for row in sheet.iter_rows(values_only=True):
        if not row or not isinstance(row[0], (datetime, date)):
            continue
        day = row[0].date() if isinstance(row[0], datetime) else row[0]
        values = row[1:8]
        if len(values) < 7 or any(not isinstance(v, (int, float)) for v in values):
            raise ValueError(f"Incomplete monetary aggregates row {day}")
        m2, nc_money, m1, m0, transferable, other_nc, fx_deposits = values
        # Published identities: M2 = NC money + FX deposits; M1 = M0 + transferable.
        if abs(m2 - (nc_money + fx_deposits)) > 1.0:
            raise ValueError(f"M2 identity failed {day}")
        if abs(m1 - (m0 + transferable)) > 1.0:
            raise ValueError(f"M1 identity failed {day}")
        if day > today:
            raise ValueError(f"Future monetary aggregates row {day}")
        rows.append({"date": day.isoformat(), "m2_bn_uzs": m2,
                     "m1_bn_uzs": m1, "m0_bn_uzs": m0,
                     "transferable_deposits_bn_uzs": transferable,
                     "other_nc_deposits_bn_uzs": other_nc,
                     "fx_deposits_bn_uzs": fx_deposits})
    if len(rows) < 100 or rows != sorted(rows, key=lambda r: r["date"]):
        raise ValueError("Monetary aggregates history incomplete or unordered")
    return {"status": "validated", "source_url": source_url,
            "index_url": INDEX_URL, "unit": "billion UZS",
            "stock_date_note": "stocks dated the 1st of the month",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "first": rows[0]["date"], "last": rows[-1]["date"],
            "observations": len(rows), "rows": rows}


def fetch_aggregates(fetcher):
    detail = discover_aggregates_url(fetcher.fetch(INDEX_URL, 2_000_000))
    url = xlsx_url(fetcher.fetch(detail, 2_000_000))
    return parse_aggregates(fetcher.fetch(url, 5_000_000), url)
