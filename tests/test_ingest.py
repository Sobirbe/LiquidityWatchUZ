import tempfile
import unittest
from pathlib import Path
from liquiditywatch.ingest import ingest
from liquiditywatch.db import connect
from liquiditywatch.reconcile import compare

class IngestionTest(unittest.TestCase):
    def test_revision_and_idempotence(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input.csv"
            args=(d,"fixture","https://example.org",p,"monthly","percent")
            p.write_text("period,series,value\n2017-01-01,rate,12\n")
            ingest(*args)
            ingest(*args)
            p.write_text("period,series,value\n2017-01-01,rate,13\n")
            ingest(*args)
            with connect(Path(d)/"observations.sqlite") as db:
                self.assertEqual(db.execute("SELECT count(*) FROM observation").fetchone()[0],2)
    def test_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input.csv"
            p.write_text("period,series,value\n2017-01-01,rate,12\n2017-01-01,rate,13\n")
            with self.assertRaises(ValueError):
                ingest(d,"fixture","https://example.org",p,"monthly","percent")
    def test_reconcile(self):
        self.assertEqual(compare(169.1,175)["status"],"material")
        self.assertEqual(compare(163,163)["status"],"match")
