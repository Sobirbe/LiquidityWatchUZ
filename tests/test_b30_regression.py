"""B30: golden fixtures, schema compatibility, citations, calculations."""
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).parent))
from test_downloads import fixture as downloads_fixture  # noqa: E402

from liquiditywatch.dashboard import render_data  # noqa: E402
from liquiditywatch.downloads import build_bundle, validate_bundle  # noqa: E402
from liquiditywatch.release_package import revision_log  # noqa: E402
from liquiditywatch.structural_breaks import build_structural_breaks  # noqa: E402

# Golden hashes for the deterministic text members of the download bundle
# built from tests/test_downloads.fixture().  XLSX/ZIP containers are
# reopened and value-checked instead: container bytes legitimately vary
# with library versions, values must not.  manifest.json embeds the XLSX
# hash, so it is consistency-checked below rather than golden-hashed.
GOLDEN = {
    "citation.txt": "70523542b878446af186f2bd5cdfddf93ea67b315c3f03462eaa479db88d6c14",
    "codebook.csv": "9924b581c85f38a78b5c652736c2ce307cc2138c4c5939d4b26acf39b3edbdf2",
    "methodology.txt": "6662955750b7fca313d62f85f8fc273697b88b11cbe3d6b96a2d9ad95aafa957",
    "observations_daily.csv": "1a8a6d1c30d5eab0d575173dcaac2c7fa04c94548b91b92077dbafd42f591591",
    "observations_interval.csv": "64110573db7cccb403ae9d58eb6398f4e6ad7febcb36b0300cb1e72351504831",
    "observations_monthly.csv": "9bdef9b57030940a8fff9f32ac222d894f9f9f37a48a62f10f5d08444c0cb67a",
    "observations_quarterly.csv": "9bdef9b57030940a8fff9f32ac222d894f9f9f37a48a62f10f5d08444c0cb67a",
    "quality.csv": "c3cb9bf9549f1f82daea69070dbe9719a83e3a4378d6a91f05803d45493ce2e0",
    "revisions.csv": "92464f846c0fa7ca4ee675549735630efc64ad84c29b61b4857ba07613a8d3b7",
    "sources.csv": "2efbc761ad4f6cb1543800c4865a89b1ac78caf79e211330677d454085729d17",
}


class GoldenBundleTest(unittest.TestCase):
    def test_golden_hashes_and_reopen(self):
        data = downloads_fixture()
        files = build_bundle(data)
        for name, digest in GOLDEN.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256(files[name]).hexdigest(), digest)
        self.assertTrue(validate_bundle(files, data))
        with zipfile.ZipFile(io.BytesIO(files["liquiditywatch-data.zip"])) as z:
            self.assertEqual(set(z.namelist()), set(files) - {"liquiditywatch-data.zip"})
            for name in GOLDEN:
                self.assertEqual(z.read(name), files[name])
        manifest = json.loads(files["manifest.json"])
        self.assertEqual({e["name"] for e in manifest["files"]},
                         set(files) - {"manifest.json", "liquiditywatch-data.zip"})
        for entry in manifest["files"]:
            payload = files[entry["name"]]
            self.assertEqual(entry["sha256"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(entry["bytes"], len(payload))

    def test_citation_accuracy(self):
        files = build_bundle(downloads_fixture())
        citation = files["citation.txt"].decode()
        self.assertIn("lw-0123456789abcdef0123", citation)
        self.assertIn("(2026-12-25)", citation)
        self.assertIn("Central Bank of Uzbekistan (cbu.uz)", citation)
        self.assertIn("derived indicators computed by LiquidityWatch UZ", citation)
        self.assertNotIn("official forecast", citation.lower())


class SchemaCompatibilityTest(unittest.TestCase):
    def test_legacy_minimal_snapshot_still_renders(self):
        # Pre-B15 shape: series + policy only, no analytical payloads.
        data = {"series": {"uzonia/daily:rate": {
                    "source": "https://cbu.uz/uzonia",
                    "points": [["2026-12-23", 13.74], ["2026-12-24", None]]}},
                "policy": {"intervals": [["2026-01-01", "2026-12-31", 14.0]],
                           "source": "https://cbu.uz/policy", "disputed": []}}
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "index.html"
            render_data(copy.deepcopy(data), out)
            html = out.read_text(encoding="utf-8")
        self.assertIn('"2026-12-24",null', html)   # missing stays null
        self.assertNotIn("/*__LIQUIDITY_DATA__*/null", html)

    def test_revision_log_golden_counts(self):
        previous = {"series": {"a": {"points": [["2026-01-01", 1.0],
                                                ["2026-01-02", 2.0],
                                                ["2026-01-03", None]]}},
                    "quarterly_reviews": [], "concentration": [],
                    "policy": {"intervals": []}}
        current = {"series": {"a": {"points": [["2026-01-01", 1.5],
                                               ["2026-01-02", None],
                                               ["2026-01-03", 3.0],
                                               ["2026-01-04", 4.0]]}},
                   "quarterly_reviews": [], "concentration": [],
                   "policy": {"intervals": []}}
        log = revision_log(previous, current)
        self.assertEqual(log["series_observations_added"], 1)
        self.assertEqual(log["series_observations_removed"], 0)
        self.assertEqual(log["values_revised"], 1)
        self.assertEqual(log["values_became_missing"], 1)
        self.assertEqual(log["values_became_available"], 1)
        self.assertEqual([e["kind"] for e in log["examples"]],
                         ["revised", "became_missing", "became_available"])


class CitationRegistryTest(unittest.TestCase):
    def test_break_citations_official_and_hashed(self):
        breaks = build_structural_breaks()["breaks"]
        self.assertGreaterEqual(len(breaks), 19)
        for record in breaks:
            url = record["source"]["url"]
            self.assertTrue(url.startswith(("https://cbu.uz/", "https://lex.uz/")),
                            url)
            self.assertRegex(record["source"]["sha256"], r"^[0-9a-f]{64}$")
            for lang in ("uz", "en", "ru"):
                self.assertTrue(record["title"][lang].strip())


class TemplateRegressionTest(unittest.TestCase):
    def test_panels_languages_no_dual_axis(self):
        html = (Path(__file__).parent.parent / "dashboard" / "index.html").read_text(
            encoding="utf-8")
        for panel in ("landing", "decompositionPanel", "regimePanel",
                      "comparisonPanel", "forecastPanel", "benchmarkPanel",
                      "modelPanel", "backtestPanel", "publicationPanel",
                      "simulatorPanel", "operationsPanel", "downloadCentre",
                      "commentaryPanel"):
            self.assertIn(panel, html)
        self.assertIn("dual axes are not used", html)
        for lang in ("uz-Cyrl", "uz-Latn", "en", "ru"):
            self.assertIn(lang, html)
        # No placeholder leakage in the shipped template.
        for bad in ("[object Object]", "undefined</", "NaN</"):
            self.assertNotIn(bad, html)


if __name__ == "__main__":
    unittest.main()
