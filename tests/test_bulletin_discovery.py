from calendar import month_name
from datetime import date
from io import BytesIO
import unittest
from urllib.error import HTTPError, URLError

from openpyxl import Workbook

from liquiditywatch.bulletin_discovery import (
    AmbiguousWorkbookError, BulletinEdition, STATISTICS_PAGE,
    discovery_report_or_unavailable, latest_editions,
    parse_listing, parse_reporting_end, select_validated_workbook,
)
from liquiditywatch.history import read_workbook
from liquiditywatch.release import history_refresh_decision


def workbook_payload(first_year=2026, last_year=2027, last_month=3, value=100.0):
    wb = Workbook()
    sheet = wb.active
    sheet.title = "4.1.1"
    for row in [
        ("IV. FINANCIAL MARKETS",),
        ("4.1. Interbank money market",),
        (None, None, None, "Table 4.1.1"),
        ("Interbank deposit operations in national currency",),
        ("Period", "Interbank deposits", None,
         "Balance of deposits at the end of period, billions of UZS"),
        (None, "volume,\nbillions of UZS", "Weighted average interest rates, percent"),
        (1, 2, 3, 4),
    ]:
        sheet.append(row)
    for year in range(first_year, last_year + 1):
        sheet.append((year, 12, 12, "x"))
        for month in range(1, (last_month if year == last_year else 12) + 1):
            sheet.append((month_name[month], value, 14.0, 90.0))
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


class FakeFetcher:
    def __init__(self, payloads):
        self.payloads = payloads
        self.calls = []

    def fetch(self, url, limit=50_000_000):
        self.calls.append(url)
        payload = self.payloads[url]
        if isinstance(payload, Exception):
            raise payload
        return payload


def listing(*entries):
    links = "".join(
        f'<a href="/en/statistics/buleten/{number}/">XLSX 1 MB {title}</a>'
        for number, title in entries
    )
    return f"<html><body>{links}</body></html>".encode()


class BulletinDiscoveryTest(unittest.TestCase):
    def test_reporting_period_title_variants(self):
        cases = {
            "Statistical bulletin of the Central bank - first half of 2027": date(2027, 6, 1),
            "Statistical bulletin of the Central bank - 2027 march": date(2027, 3, 1),
            "Statistical bulletin of the Central bank - September 2027": date(2027, 9, 1),
            "Statistical bulletin of the Central bank - 9 months of 2027": date(2027, 9, 1),
            "Statistical bulletin of the Central bank - January-December 2027": date(2027, 12, 1),
            "Statistical bulletin of the Central bank - III quarters of 2027": date(2027, 9, 1),
            "Statistical bulletin of the Central bank - 2027 year": date(2027, 12, 1),
        }
        for title, expected in cases.items():
            with self.subTest(title=title):
                self.assertEqual(parse_reporting_end(title), expected)

    def test_listing_deduplicates_and_quarantines_unparseable(self):
        payload = listing(
            (10, "Statistical bulletin of the Central bank - first half of 2026"),
            (10, "Statistical bulletin of the Central bank - first half of 2026"),
            (11, "Statistical bulletin of the Central bank - 2027 march"),
            (12, "Statistical bulletin of the Central bank - special edition"),
        )
        discovery = parse_listing(payload)
        self.assertEqual(len(discovery.editions), 2)
        self.assertEqual(len(discovery.quarantined), 1)
        # A future-dated edition does not displace the current verified period.
        self.assertEqual(
            [e.reporting_end for e in latest_editions(discovery, today=date(2026, 12, 25))],
            [date(2026, 6, 1)],
        )
        self.assertEqual(
            [e.reporting_end for e in latest_editions(discovery, today=date(2027, 4, 1))],
            [date(2027, 3, 1)],
        )

    def test_future_workbook_coverage_needs_no_annual_code_change(self):
        rows = read_workbook(
            workbook_payload(), expected_end=date(2027, 3, 1), today=date(2027, 4, 1)
        )
        self.assertEqual((min(rows), max(rows), len(rows)),
                         ("2026-01-01", "2027-03-01", 15))
        with self.assertRaisesRegex(ValueError, "future reporting month"):
            read_workbook(workbook_payload(), today=date(2027, 2, 1))
        with self.assertRaisesRegex(ValueError, "edition reports"):
            read_workbook(
                workbook_payload(), expected_end=date(2027, 6, 1), today=date(2027, 7, 1)
            )

    def test_multiple_candidates_validate_and_quarantine(self):
        edition = BulletinEdition(
            "Statistical bulletin - 2027 march",
            "https://cbu.uz/en/statistics/buleten/11/",
            date(2027, 3, 1),
        )
        detail = b'''<a href="/upload/bad.xlsx">bad</a>
                      <a href="/upload/good.xlsx">good</a>
                      <a href="/upload/good.xlsx">duplicate</a>
                      <a href="https://example.com/evil.xlsx">evil</a>'''
        fetcher = FakeFetcher({
            edition.page_url: detail,
            "https://cbu.uz/upload/bad.xlsx": b"PK-not-a-workbook",
            "https://cbu.uz/upload/good.xlsx": workbook_payload(),
        })
        selected = select_validated_workbook(
            (edition,), fetcher,
            lambda payload, expected, today: read_workbook(
                payload, expected_end=expected, today=today),
            today=date(2027, 4, 1),
        )
        self.assertEqual(selected.url, "https://cbu.uz/upload/good.xlsx")
        self.assertEqual(selected.audit["candidate_count"], 2)
        self.assertEqual(len(selected.audit["quarantined"]), 2)

    def test_distinct_validated_candidates_are_ambiguous(self):
        edition = BulletinEdition(
            "Statistical bulletin - 2027 march",
            "https://cbu.uz/en/statistics/buleten/11/",
            date(2027, 3, 1),
        )
        fetcher = FakeFetcher({
            edition.page_url: b'<a href="/upload/a.xlsx">a</a><a href="/upload/b.xlsx">b</a>',
            "https://cbu.uz/upload/a.xlsx": workbook_payload(value=100),
            "https://cbu.uz/upload/b.xlsx": workbook_payload(value=101),
        })
        with self.assertRaises(AmbiguousWorkbookError):
            select_validated_workbook(
                (edition,), fetcher,
                lambda payload, expected, today: read_workbook(
                    payload, expected_end=expected, today=today),
                today=date(2027, 4, 1),
            )

    def test_release_decision_new_unchanged_revised_and_failure(self):
        payload = workbook_payload()
        page = "https://cbu.uz/en/statistics/buleten/11/"
        fetcher = FakeFetcher({
            STATISTICS_PAGE: listing(
                (11, "Statistical bulletin of the Central bank - 2027 march")),
            page: b'<a href="/upload/good.xlsx">good</a>',
            "https://cbu.uz/upload/good.xlsx": payload,
        })
        baseline = {"release": {"history": {
            "last": "2026-06-01",
            "workbook": {"sha256": "old", "reporting_end": "2026-06-01"},
        }}}
        need, audit, _selected = history_refresh_decision(baseline, fetcher, today=date(2027, 4, 1))
        self.assertTrue(need)
        self.assertEqual(audit["change"], "new_publication")

        baseline["release"]["history"].update({
            "last": "2027-03-01",
            "workbook": {"sha256": audit["sha256"], "reporting_end": "2027-03-01"},
        })
        need, audit, _selected = history_refresh_decision(baseline, fetcher, today=date(2027, 4, 1))
        self.assertFalse(need)
        self.assertEqual(audit["change"], "unchanged")

        baseline["release"]["history"]["workbook"]["sha256"] = "different"
        need, audit, _selected = history_refresh_decision(baseline, fetcher, today=date(2027, 4, 1))
        self.assertTrue(need)
        self.assertEqual(audit["change"], "revised_or_previously_unavailable_publication")

        failing = FakeFetcher({STATISTICS_PAGE: OSError("source unavailable")})
        need, audit, _selected = history_refresh_decision(baseline, failing, today=date(2027, 4, 1))
        self.assertFalse(need)
        self.assertEqual(audit["status"], "unavailable")
        self.assertEqual(audit["preserved_history_last"], "2027-03-01")


    def test_transport_failure_is_source_unavailable_not_nothing_new(self):
        page = "https://cbu.uz/en/statistics/buleten/11/"
        cases = [
            FakeFetcher({STATISTICS_PAGE: URLError("connection dropped")}),
            FakeFetcher({STATISTICS_PAGE: TimeoutError("timed out")}),
            FakeFetcher({
                STATISTICS_PAGE: listing(
                    (11, "Statistical bulletin of the Central bank - 2027 march")),
                page: ConnectionResetError("reset by peer"),
            }),
            FakeFetcher({
                STATISTICS_PAGE: listing(
                    (11, "Statistical bulletin of the Central bank - 2027 march")),
                page: b'<a href="/upload/good.xlsx">good</a>',
                "https://cbu.uz/upload/good.xlsx": URLError("dropped"),
            }),
        ]
        for fetcher in cases:
            report = discovery_report_or_unavailable(
                lambda f=fetcher: f,
                validator=lambda payload, expected, today: read_workbook(
                    payload, expected_end=expected, today=today),
                today=date(2027, 4, 1), known_page=page, known_sha256="abc")
            self.assertEqual(report["status"], "source_unavailable")
            self.assertEqual(report["change"], "unknown_source_unavailable")
            self.assertFalse(report["last_complete_check_advanced"])
            self.assertEqual((report["known_page"], report["known_sha256"]),
                             (page, "abc"))

    def test_validation_and_code_breaks_still_fail_loudly(self):
        page = "https://cbu.uz/en/statistics/buleten/11/"
        validator = lambda payload, expected, today: read_workbook(
            payload, expected_end=expected, today=today)
        # Listing parses but contains no editions: structural break.
        with self.assertRaisesRegex(ValueError, "No statistical bulletin"):
            discovery_report_or_unavailable(
                lambda: FakeFetcher({STATISTICS_PAGE: b"<html></html>"}),
                validator=validator, today=date(2027, 4, 1))
        # Workbook downloads but does not validate.
        with self.assertRaisesRegex(ValueError, "No validated bulletin"):
            discovery_report_or_unavailable(
                lambda: FakeFetcher({
                    STATISTICS_PAGE: listing(
                        (11, "Statistical bulletin of the Central bank - 2027 march")),
                    page: b'<a href="/upload/bad.xlsx">bad</a>',
                    "https://cbu.uz/upload/bad.xlsx": b"PK-not-a-workbook",
                }), validator=validator, today=date(2027, 4, 1))
        # Non-retryable HTTP is not a timeout.
        with self.assertRaises(HTTPError):
            discovery_report_or_unavailable(
                lambda: FakeFetcher({STATISTICS_PAGE: HTTPError(
                    STATISTICS_PAGE, 404, "not found", None, None)}),
                validator=validator, today=date(2027, 4, 1))


if __name__ == "__main__":
    unittest.main()
