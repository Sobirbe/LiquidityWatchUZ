import copy
import json
from pathlib import Path
import tempfile
import unittest
from liquiditywatch.dashboard import read_research_input

class ResearchInputTest(unittest.TestCase):
    def setUp(self):
        self.path=Path(__file__).resolve().parent.parent/"dashboard"/"research-input.json"
        self.data=json.loads(self.path.read_text())

    def check(self, data):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"input.json"
            path.write_text(json.dumps(data))
            return read_research_input(path)

    def test_reviewed_data(self):
        rem=read_research_input(self.path)["remittances"]
        self.assertGreaterEqual(len(rem["rows"]),93)
        self.assertEqual(rem["rows"][0]["period"],"2019-01")
        self.assertEqual(rem["rows"][-1]["period"],"2026-09")
        self.assertEqual(rem["rows"][-1]["usd_million"],1924)
        self.assertTrue(all(r["source"] in rem["sources"] for r in rem["rows"]))

    def test_duplicate_or_invalid_value(self):
        for mutate in (lambda r:r["rows"].append(copy.deepcopy(r["rows"][-1])),
                       lambda r:r["rows"][0].update(usd_million=0),
                       lambda r:r["rows"][0].update(period="2020-13"),
                       lambda r:r["rows"][0].update(source="unknown")):
            data=copy.deepcopy(self.data)
            mutate(data["remittances"])
            with self.assertRaises(ValueError):
                self.check(data)

    def test_unofficial_source_and_units(self):
        for mutate in (lambda r:r["sources"].update(E="https://example.com/"),
                       lambda r:r.update(unit="UZS"),
                       lambda r:r.update(data_blob_sha="unverified")):
            data=copy.deepcopy(self.data)
            mutate(data["remittances"])
            with self.assertRaises(ValueError):
                self.check(data)
