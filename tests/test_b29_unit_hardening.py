"""B29: download security, malformed-input fuzz and property checks."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from email.message import Message
import io
import random
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request
import zipfile

from liquiditywatch.acquire import (
    check_url, fetch, retry_delay, validate_payload_type)
from liquiditywatch.bulletin_discovery import parse_listing, parse_reporting_end
from liquiditywatch.comparisons import compare
from liquiditywatch.daily import parse as parse_daily
from liquiditywatch.forecast_benchmarks import benchmark_forecasts
from liquiditywatch.forecast_publication import add_business_days
from liquiditywatch.structural_liquidity import (
    StockObservation, compute_structural_liquidity)


class _Response:
    def __init__(self, payload=b"<html>ok</html>", url="https://cbu.uz/x",
                 headers=None):
        self.payload = payload
        self.url = url
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = value

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self.url

    def read(self, limit=-1):
        return self.payload if limit < 0 else self.payload[:limit]


class _Opener:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def open(self, request, timeout=None):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _http_error(code, retry_after=None):
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return HTTPError("https://cbu.uz/x", code, "error", headers, None)


class DownloadSecurityTest(unittest.TestCase):
    def test_ssrf_lookalikes_rejected(self):
        bad = [
            "http://cbu.uz/x", "https://cbu.uz.evil.example/x",
            "https://evil-cbu.uz/x", "https://cbu.uz@evil.example/x",
            "https://user:pass@cbu.uz/x", "https://cbu.uz:8443/x",
            "https://cbu.uz./x", "https://127.0.0.1/x",
            "https://[::1]/x", "https://cbu.uz\\@evil.example/x",
            "https://cbu.uz/x y", "https://cbu.uz/x#fragment",
            "https://cbu.uz:99999/x", "", None, 42,
            "https://cbu.uz/" + "a" * 5000,
        ]
        for url in bad:
            with self.subTest(url=url), self.assertRaises(ValueError):
                check_url(url)
        self.assertEqual(check_url("https://cbu.uz/en/statistics/?a=1"),
                         "https://cbu.uz/en/statistics/?a=1")
        self.assertEqual(check_url("https://cbu.uz:443/x"), "https://cbu.uz:443/x")

    def test_fetch_retries_retryable_only_with_jitter_and_retry_after(self):
        delays = []
        opener = _Opener([_http_error(429, retry_after=7),
                          URLError("down"), _Response()])
        payload = fetch(opener, Request("https://cbu.uz/x"), 5,
                        sleep=delays.append, rng=random.Random(1))
        self.assertEqual(payload, b"<html>ok</html>")
        self.assertEqual(delays[0], 7.0)          # Retry-After honoured
        self.assertTrue(0 <= delays[1] <= 10)     # full jitter ceiling
        for code in (400, 401, 403, 404):
            opener = _Opener([_http_error(code)])
            with self.assertRaises(HTTPError):
                fetch(opener, Request("https://cbu.uz/x"), 5,
                      sleep=lambda _: None)
            self.assertEqual(opener.calls, 1)
        self.assertEqual(retry_delay(0, _http_error(503, 9999)), 120.0)

    def test_fetch_size_and_final_url_enforced(self):
        request = Request("https://cbu.uz/x")
        with self.assertRaisesRegex(ValueError, "size limit"):
            fetch(_Opener([_Response(b"x" * 101)]), request, 5, limit=100)
        with self.assertRaisesRegex(ValueError, "size limit"):
            fetch(_Opener([_Response(b"x", headers={"Content-Length": "101"})]),
                  request, 5, limit=100)
        with self.assertRaises(ValueError):  # redirect escaped official host
            fetch(_Opener([_Response(url="https://evil.example/x")]),
                  request, 5)
        with self.assertRaises(ValueError):  # request itself off-host
            fetch(_Opener([_Response()]), Request("https://evil.example/x"), 5)

    def test_payload_types_reject_substitutions(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("xl/worksheets/sheet1.xml", "<worksheet/>")
        validate_payload_type(buffer.getvalue(), "xlsx")
        for payload, kind in [
                (b"<html>not a workbook</html>", "xlsx"),
                (b"PK\x03\x04truncated", "xlsx"),
                (b"<html>not pdf</html>", "pdf"),
                (b"%PDF-1.7", "html"), (b"", "html"),
                (b"{not json", "json"), (b"{}", "exe")]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate_payload_type(payload, kind)
        validate_payload_type(b"%PDF-1.7 body", "pdf")
        validate_payload_type(b'{"a": 1}', "json")


class MalformedInputFuzzTest(unittest.TestCase):
    def test_random_garbage_never_parses_as_data(self):
        rng = random.Random(20261225)
        for _ in range(60):
            payload = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 400)))
            with self.assertRaises(Exception):
                parse_daily("uzonia", payload)
            with self.assertRaises(Exception):
                parse_listing(payload)
        for title in ("", "Statistical bulletin", "Statistical bulletin 2026 2027",
                      "Statistical bulletin 13 months of 2026",
                      "Statistical bulletin V quarter 2026", None, 7):
            with self.assertRaises((ValueError, TypeError, AttributeError)):
                parse_reporting_end(title)


class PropertyTest(unittest.TestCase):
    def test_identity_random_components_and_missing(self):
        rng = random.Random(7)
        day = "2026-12-21"
        for _ in range(200):
            values = [Decimal(rng.randrange(0, 200000)) / 100
                      for _ in range(4)]
            inputs = [StockObservation(role, day, value, unit="bn", currency="UZS", source="src")
                      for role, value in zip("CRAP", values)]
            result = compute_structural_liquidity(*inputs)
            expected = values[0] - values[1] + values[2] - values[3]
            self.assertEqual(Decimal(str(result["value"])), expected)
            inputs[3] = StockObservation("P", day, None, unit="bn", currency="UZS", source="src")
            missing = compute_structural_liquidity(*inputs)
            self.assertIsNone(missing["value"])  # never zero-filled

    def test_transforms_preserve_order_and_missing(self):
        rng = random.Random(11)
        periods = [f"2026-01-{day:02d}" for day in range(1, 29)]
        base = [rng.uniform(1, 100) for _ in periods]
        maps = {"a": dict(zip(periods, base)),
                "b": dict(zip(periods, [2 * v + 3 for v in base]))}
        del maps["a"][periods[3]]  # extract() drops missing before compare()
        for transform in ("level", "index100", "zscore", "standardised"):
            result = compare(list(maps.values()), transform)
            self.assertEqual(result["matched_periods"], periods[:3] + periods[4:])
            for values in result["transformed"]:
                self.assertEqual(len(values), len(result["matched_periods"]))

    def test_benchmarks_finite_or_unavailable_and_business_days(self):
        rng = random.Random(3)
        for _ in range(100):
            train = [None if rng.random() < 0.1 else rng.uniform(-10, 50)
                     for _ in range(60)]
            for result in benchmark_forecasts(train, 5, "daily").values():
                if result["status"] == "available":
                    self.assertTrue(all(v == v and abs(v) != float("inf")
                                        for v in result["values"]))
        origin = "2026-12-24"  # Thursday
        self.assertEqual(add_business_days(origin, 5), "2026-12-31")
        for steps in range(1, 80):
            target = date.fromisoformat(add_business_days(origin, steps))
            self.assertLess(target.weekday(), 5)
            self.assertGreater(target, date(2026, 12, 24))

    def test_timezone_offsets_same_instant(self):
        tashkent = datetime(2026, 12, 25, 22, 0,
                            tzinfo=timezone(timedelta(hours=5)))
        self.assertEqual(tashkent.astimezone(timezone.utc).hour, 17)
        self.assertEqual(
            tashkent.astimezone(timezone.utc).isoformat(),
            "2026-12-25T17:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
