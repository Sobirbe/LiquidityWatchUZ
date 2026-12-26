import unittest
from email.message import Message
from urllib.error import HTTPError

from liquiditywatch.cbuss import (
    CBUSS_ORIGIN, CBUSS_ROBOTS, check_cbuss_url, parse_homepage, probe_cbuss,
)


class FakeResponse:
    def __init__(self, url, payload, status=200, content_type="text/html"):
        self.url = url
        self.payload = payload
        self.status = status
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self.url

    def read(self, limit):
        return self.payload[:limit]


class FakeOpener:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def open(self, request, timeout):
        self.calls.append((request.full_url, timeout))
        result = self.responses[request.full_url]
        if isinstance(result, Exception):
            raise result
        return result


class CbussProbeTest(unittest.TestCase):
    def test_strict_origin(self):
        self.assertEqual(check_cbuss_url(CBUSS_ORIGIN), CBUSS_ORIGIN)
        for url in ("http://cbuss.uz/", "https://www.cbuss.uz/",
                    "https://cbuss.uz.evil.test/", "https://user@cbuss.uz/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                check_cbuss_url(url)

    def test_robots_unavailable_fails_safe_without_homepage_fetch(self):
        opener = FakeOpener({CBUSS_ROBOTS: ConnectionResetError("closed")})
        report = probe_cbuss(opener, sleep=lambda _: None)
        self.assertEqual(report["status"], "unavailable")
        self.assertEqual(report["source_state"], "source_temporarily_unavailable")
        self.assertEqual(report["production_source"], "cbu_bulletin_fallback")
        self.assertEqual(report["integration"], "not_integrated")
        self.assertEqual([call[0] for call in opener.calls], [CBUSS_ROBOTS, CBUSS_ROBOTS])

    def test_robots_disallow_and_auth(self):
        opener = FakeOpener({
            CBUSS_ROBOTS: FakeResponse(CBUSS_ROBOTS, b"User-agent: *\nDisallow: /\n",
                                       content_type="text/plain"),
        })
        self.assertEqual(probe_cbuss(opener)["status"], "robots_disallowed")
        self.assertEqual(len(opener.calls), 1)

        opener = FakeOpener({
            CBUSS_ROBOTS: HTTPError(CBUSS_ROBOTS, 403, "Forbidden", None, None),
        })
        self.assertEqual(probe_cbuss(opener)["status"], "auth_required")

    def test_catalogue_signals_are_candidates_not_imports(self):
        page = b"""<html><head><title>CBUSS</title></head><body>
        <a href="/databank">DataBank</a>
        <a href="/publication-calendar">Publication Calendar</a>
        <a href="/metadata">Metadata</a>
        <a href="/export.csv">CSV</a>
        <a href="https://example.com/export.xlsx">off origin</a>
        </body></html>"""
        opener = FakeOpener({
            CBUSS_ROBOTS: FakeResponse(CBUSS_ROBOTS, b"User-agent: *\nAllow: /\n",
                                       content_type="text/plain"),
            CBUSS_ORIGIN: FakeResponse(CBUSS_ORIGIN, page),
        })
        report = probe_cbuss(opener)
        self.assertEqual(report["status"], "accessible_catalogue_candidate")
        self.assertEqual(report["integration"], "not_integrated")
        self.assertEqual(len(report["observed"]["download_links"]), 1)
        self.assertEqual(len(report["observed"]["quarantined_links"]), 1)
        self.assertIn("sha256", report)

    def test_js_shell_and_password_form_classification(self):
        shell = b'<html><head><title>CBUSS</title><script src="/app.js"></script></head><body><div id="root"></div></body></html>'
        observed = parse_homepage(shell)
        self.assertEqual(observed["script_count"], 1)
        opener = FakeOpener({
            CBUSS_ROBOTS: HTTPError(CBUSS_ROBOTS, 404, "Not Found", None, None),
            CBUSS_ORIGIN: FakeResponse(CBUSS_ORIGIN, shell),
        })
        self.assertEqual(probe_cbuss(opener)["status"],
                         "accessible_js_shell_unvalidated")

        login = b'<html><body><form><input type="password" name="password"></form></body></html>'
        opener = FakeOpener({
            CBUSS_ROBOTS: HTTPError(CBUSS_ROBOTS, 404, "Not Found", None, None),
            CBUSS_ORIGIN: FakeResponse(CBUSS_ORIGIN, login),
        })
        self.assertEqual(probe_cbuss(opener)["status"], "auth_required")

    def test_oversized_homepage_is_unavailable(self):
        opener = FakeOpener({
            CBUSS_ROBOTS: HTTPError(CBUSS_ROBOTS, 404, "Not Found", None, None),
            CBUSS_ORIGIN: FakeResponse(CBUSS_ORIGIN, b"x" * 1_000_001),
        })
        report = probe_cbuss(opener)
        self.assertEqual(report["status"], "unavailable")
        self.assertIn("size limit", report["reason"])


if __name__ == "__main__":
    unittest.main()
