import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from liquiditywatch import liquidity_review as lr
from liquiditywatch.db import connect


def pages(body):
    return ["Money Market and Liquidity Review I quarter of 2026", body,
            "x", "x", "x"]


class ListingTest(unittest.TestCase):
    def test_quarter_titles(self):
        self.assertEqual(lr.parse_quarter_title(
            "Money market and liquidity review for III quarter of 2026"), "2026-Q3")
        self.assertEqual(lr.parse_quarter_title(
            "Money Market and Liquidity Review 2026 Q1"), "2026-Q1")

    def test_listing_dedupes_and_quarantines_conflicts(self):
        html = b"""<html><body>
        <a href="/a.pdf">pdf 700 KB Money market and liquidity review I quarter of 2026</a>
        <a href="/a.pdf">pdf 700 KB Money market and liquidity review I quarter of 2026</a>
        <a href="/b.pdf">Money market and liquidity review II quarter of 2026</a>
        <a href="/c.pdf">Money market and liquidity review II quarter of 2026</a>
        <a href="/d.pdf">Money market and liquidity review II quarter of 2026</a>
        <a href="https://example.com/e.pdf">Money market and liquidity review III quarter of 2026</a>
        </body></html>"""
        editions, quarantined = lr.parse_listing(html)
        self.assertEqual([e.quarter for e in editions], ["2026-Q1"])
        self.assertEqual(len(quarantined), 3)


class ExtractionTest(unittest.TestCase):
    def test_benchmarks_measure_and_page(self):
        for quarter, value in (("2026-Q1", "55.4"), ("2026-Q2", "74.4"),
                               ("2026-Q3", "87.3")):
            body = (f"The structural liquidity surplus averaged {value} "
                    "trillion soums during the quarter.")
            # Use a sentence shape present in the genuine reviews.
            body = ("The total liquidity position of the banking system "
                    f"amounted to an average of {value} trillion soums.")
            result = lr.extract_review(pages(body), quarter)
            item = next(o for o in result["observations"]
                        if o["indicator"] == "structural_liquidity")
            self.assertEqual(item["value"], value)
            self.assertEqual(item["measure_type"], "quarterly_average_stock")
            self.assertEqual(item["page"], 2)

    def test_missing_is_unavailable_not_zero(self):
        result = lr.extract_review(pages("No figures here."), "2026-Q1")
        self.assertEqual(result["observations"], [])
        self.assertIn("structural_liquidity", result["required_missing"])
        self.assertTrue(all(u["status"] == "unavailable"
                            for u in result["unavailable"]))

    def test_conflicting_values_quarantined(self):
        body = ("The total liquidity position of the banking system amounted "
                "to an average of 55.4 trillion soums. The total liquidity "
                "position of the banking system amounted to an average of "
                "56.4 trillion soums.")
        result = lr.extract_review(pages(body), "2026-Q1")
        self.assertNotIn("structural_liquidity",
                         [o["indicator"] for o in result["observations"]])
        self.assertTrue(result["quarantined"])

    def test_arithmetic_failure_quarantines_participants(self):
        body = ("During the quarter, deposit transactions amounting to 10 "
                "trillion sums and repo transactions amounting to 20 trillion "
                "sums were carried out between banks. Transactions amounting "
                "to 99 trillion sums were made in the money market.")
        result = lr.extract_review(pages(body), "2026-Q1")
        indicators = [o["indicator"] for o in result["observations"]]
        self.assertNotIn("interbank_turnover_total", indicators)
        self.assertNotIn("interbank_deposit_turnover", indicators)
        self.assertTrue(any(c["status"] == "failed" for c in result["checks"]))


class FakeFetcher:
    def __init__(self, listing, pdfs):
        self.listing = listing
        self.pdfs = pdfs

    def fetch(self, url, limit=None):
        if url == lr.REVIEW_PAGE:
            return self.listing
        return self.pdfs[url]


class ImportTest(unittest.TestCase):
    def _run(self, root, value):
        listing = (b'<html><body><a href="https://cbu.uz/review.pdf">'
                   b'Money market and liquidity review I quarter of 2026</a>'
                   b'</body></html>')
        body = ("The total liquidity position of the banking system amounted "
                f"to an average of {value} trillion soums.")
        fetcher = FakeFetcher(listing, {"https://cbu.uz/review.pdf": b"%PDF-" + value.encode()})
        with mock.patch.object(lr, "pdf_pages", return_value=pages(body)):
            return lr.import_reviews(Path(root), fetcher, today=date(2026, 12, 25))

    def test_import_idempotent_and_revision_conflict_preserved(self):
        with tempfile.TemporaryDirectory() as root:
            first = self._run(root, "55.4")
            second = self._run(root, "55.4")
            self.assertEqual(first["publications"][0]["accepted_current"], 1)
            self.assertEqual(second["publications"][0]["accepted_current"], 1)
            revised = self._run(root, "56.4")
            self.assertTrue(revised["publications"][0]["quarantined"])
            with connect(Path(root) / "observations.sqlite") as db:
                rows = lr.load_quarterly_reviews(db)
                pubs = db.execute(
                    "SELECT count(*) FROM quarterly_review_publication").fetchone()[0]
            self.assertEqual(pubs, 2)
            self.assertEqual(rows[0]["value"], 55.4)
            self.assertTrue(rows[0]["source"].endswith("#page=2"))

    def test_future_review_quarantined(self):
        listing = (b'<html><body><a href="https://cbu.uz/review.pdf">'
                   b'Money market and liquidity review I quarter of 2027</a>'
                   b'</body></html>')
        fetcher = FakeFetcher(listing, {})
        with tempfile.TemporaryDirectory() as root:
            audit = lr.import_reviews(Path(root), fetcher, today=date(2026, 12, 25))
        self.assertEqual(audit["publications"][0]["status"], "quarantined")


if __name__ == "__main__":
    unittest.main()
