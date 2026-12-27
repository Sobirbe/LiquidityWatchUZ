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


def discover_table_url(index_html, title):
    text = index_html.decode("utf-8", "replace") if isinstance(index_html, bytes) else index_html
    for match in re.finditer(
            r'href="(/en/statistics/dks/\d+/)"[^>]*>\s*<div class="link_box__title">([^<]+)</div>',
            text):
        if match.group(2).strip() == title:
            return "https://cbu.uz" + match.group(1)
    raise ValueError(f"{title} table not found on CBU index")


def discover_aggregates_url(index_html):
    return discover_table_url(index_html, TITLE)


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


BANK_SURVEY_TITLE = "Other depository corporations (commercial banks) survey"
_BANK_ROWS = {
    "claims_other_sectors_bn_uzs":
        "Claims on other sectors (loans and other financial claims)",
    "claims_other_financial_bn_uzs": "Claims on other financial corporations",
    "claims_state_local_bn_uzs": "Claims on state and local government",
    "claims_public_nonfinancial_bn_uzs":
        "Claims on public nonfinancial corporations",
    "claims_private_bn_uzs": "Claims on private sector",
    "transferable_deposits_bn_uzs":
        "Transferable deposits included in broad money",
    "other_deposits_bn_uzs": "Other deposits included in broad money",
    "deposits_excluded_bn_uzs": "Deposits excluded from broad money",
}


def parse_bank_survey(payload, source_url, today=None):
    """Commercial-bank survey stocks.  Claims on other sectors are loans
    *and other financial claims* (the CBU label), never relabelled pure
    loans; the survey publishes no currency split, so credit dollarization
    stays unavailable.  Sector identity checked every month."""
    import openpyxl
    today = today or date.today()
    workbook = openpyxl.load_workbook(io.BytesIO(payload), data_only=True,
                                      read_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    grid = list(sheet.iter_rows(values_only=True))
    if not grid or "OTHER DEPOSITORY CORPORATIONS" not in str(grid[0][0] or ""):
        raise ValueError("Bank survey title mismatch")
    header = next((r for r in grid if r and r[0] == "Billions of UZS"), None)
    if header is None:
        raise ValueError("Bank survey unit header missing")
    dates = []
    for value in header[1:]:
        if value is None:
            break
        day = value.date() if isinstance(value, datetime) else value
        if not isinstance(day, date):
            raise ValueError("Bank survey date header is not a date")
        dates.append(day)
    if len(dates) < 100 or dates != sorted(dates) or dates[-1] > today:
        raise ValueError("Bank survey dates incomplete, unordered or future")
    series = {}
    for row in grid:
        if row and isinstance(row[0], str) and row[0].strip() in _BANK_ROWS.values():
            label = row[0].strip()
            if label in series:
                raise ValueError(f"Duplicate bank survey row {label}")
            values = row[1:1 + len(dates)]
            if len(values) < len(dates) or any(
                    not isinstance(v, (int, float)) for v in values):
                raise ValueError(f"Incomplete bank survey row {label}")
            series[label] = [float(v) for v in values]
    if set(series) != set(_BANK_ROWS.values()):
        raise ValueError("Bank survey rows missing: "
                         f"{sorted(set(_BANK_ROWS.values()) - set(series))}")
    rows = []
    for i, day in enumerate(dates):
        record = {"date": day.isoformat()}
        for field, label in _BANK_ROWS.items():
            record[field] = series[label][i]
        parts = sum(record[k] for k in (
            "claims_other_financial_bn_uzs", "claims_state_local_bn_uzs",
            "claims_public_nonfinancial_bn_uzs", "claims_private_bn_uzs"))
        if abs(record["claims_other_sectors_bn_uzs"] - parts) > 1.0:
            raise ValueError(f"Claims sector identity failed {day}")
        record["deposits_bn_uzs"] = round(
            record["transferable_deposits_bn_uzs"]
            + record["other_deposits_bn_uzs"]
            + record["deposits_excluded_bn_uzs"], 3)
        if record["deposits_bn_uzs"] <= 0 or \
                record["claims_other_sectors_bn_uzs"] <= 0:
            raise ValueError(f"Non-positive bank survey stock {day}")
        rows.append(record)
    return {"status": "validated", "source_url": source_url,
            "index_url": INDEX_URL, "unit": "billion UZS",
            "stock_date_note": "stocks dated the 1st of the month",
            "claims_note": "claims on other sectors = loans and other "
                           "financial claims (CBU label), not pure loans",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "first": rows[0]["date"], "last": rows[-1]["date"],
            "observations": len(rows), "rows": rows}


def fetch_bank_survey(fetcher):
    detail = discover_table_url(fetcher.fetch(INDEX_URL, 2_000_000),
                                BANK_SURVEY_TITLE)
    url = xlsx_url(fetcher.fetch(detail, 2_000_000))
    return parse_bank_survey(fetcher.fetch(url, 5_000_000), url)
