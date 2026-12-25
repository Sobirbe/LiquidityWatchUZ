"""B32 chaos matrix: every failure preserves last-known-good production."""
from email.message import Message
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request

sys.path.insert(0, str(Path(__file__).parent))
from test_b29_unit_hardening import _Opener, _Response, _http_error  # noqa: E402
from test_release_package import snapshot, writer_for  # noqa: E402

from liquiditywatch.acquire import fetch, validate_payload_type  # noqa: E402
from liquiditywatch.bulletin_discovery import (  # noqa: E402
    BulletinEdition, select_validated_workbook)
from liquiditywatch.daily import parse as parse_daily  # noqa: E402
from liquiditywatch.release_package import (  # noqa: E402
    atomic_package, failure_diagnostic, verify_package)
from datetime import date  # noqa: E402


class ChaosMatrixTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        atomic_package(self.root / "production", writer_for(snapshot()))
        self.before = {p.name: p.read_bytes()
                       for p in (self.root / "production").iterdir()}

    def tearDown(self):
        # Invariant after every chaos case: production byte-identical.
        after = {p.name: p.read_bytes()
                 for p in (self.root / "production").iterdir()}
        self.assertEqual(self.before, after)
        verify_package(self.root / "production")
        self.tmp.cleanup()

    def test_timeout_429_5xx_exhaust_retries_then_fail_closed(self):
        request = Request("https://cbu.uz/x")
        for outcomes in ([TimeoutError("t")] * 4,
                         [_http_error(429)] * 4,
                         [_http_error(503)] * 4,
                         [URLError("dns")] * 4,
                         [ConnectionError("reset")] * 4):
            with self.assertRaises(Exception):
                fetch(_Opener(outcomes), request, 5, sleep=lambda _: None,
                      rng=random.Random(1))

    def test_transient_then_success_recovers(self):
        opener = _Opener([_http_error(502), TimeoutError("t"), _Response()])
        self.assertEqual(fetch(opener, Request("https://cbu.uz/x"), 5,
                               sleep=lambda _: None, rng=random.Random(1)),
                         b"<html>ok</html>")

    def test_truncated_and_html_as_xlsx_quarantined(self):
        edition = BulletinEdition(
            "Statistical bulletin first half of 2026",
            "https://cbu.uz/en/statistics/buleten/1/", date(2026, 6, 1))
        detail = b'<html><a href="https://cbu.uz/wb.xlsx">wb</a></html>'

        class Fetcher:
            def __init__(self, payload):
                self.payload = payload

            def fetch(self, url, limit):
                return detail if url.endswith("/1/") else self.payload

        for payload in (b"<html>error page</html>", b"PK\x03\x04truncated",
                        b"", b"%PDF-1.7 not a workbook"):
            with self.subTest(payload=payload[:12]):
                with self.assertRaisesRegex(ValueError, "quarantined|No validated"):
                    select_validated_workbook(
                        (edition,), Fetcher(payload),
                        lambda p, end, today: {"2026-06-01": (1,)},
                        today=date(2026, 12, 25))
        with self.assertRaises(ValueError):
            validate_payload_type(b"<html>x</html>", "xlsx")

    def test_duplicate_conflict_future_rows_quarantined_not_averaged(self):
        headers = ("Sana", "1 kun (overnayt)", "2-7 kun", "8-30 kun",
                   "30 kundan yuqori")
        rows = [("03.01.2024", "1", "", "", ""),
                ("03.01.2024", "2", "", "", ""),      # conflict
                ("04.01.2024", "5", "", "", ""),
                ("04.01.2024", "5", "", "", ""),      # exact duplicate
                ("01.01.2999", "9", "", "", "")]      # future
        html = "<html><table><tr>" + "".join(
            f"<th>{h}</th>" for h in headers) + "</tr>" + "".join(
            "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>"
            for row in rows) + "</table></html>"
        parsed, issues = parse_daily("interbank_repo", html.encode())
        self.assertNotIn("2024-01-03", parsed)        # conflict excluded
        self.assertIn("2024-01-04", parsed)
        self.assertNotIn("2999-01-01", parsed)
        self.assertTrue(any(kind == "quarantine" for kind, _ in issues))

    def test_partial_deploy_and_empty_candidate_never_promote(self):
        def partial(staging):
            (staging / "snapshot.json").write_text("{}")
            raise ConnectionError("deploy interrupted")
        with self.assertRaises(ConnectionError):
            atomic_package(self.root / "candidate", partial)
        self.assertFalse((self.root / "candidate").exists())
        self.assertEqual({p.name for p in self.root.iterdir()}, {"production"})

    def test_diagnostic_redacted_bounded_and_actionable(self):
        diagnostic = failure_diagnostic(
            "release_build",
            RuntimeError("GET https://cbu.uz/x?token=abc failed "
                         "Authorization: Bearer xyz " + "y" * 500))
        text = json.dumps(diagnostic)
        self.assertNotIn("abc", text)
        self.assertNotIn("xyz", text)
        self.assertLessEqual(len(diagnostic["message"]), 240)
        self.assertTrue(diagnostic["production_preserved"])
        self.assertEqual(diagnostic["stage"], "release_build")


if __name__ == "__main__":
    unittest.main()
