import unittest
import tempfile
from pathlib import Path
from liquiditywatch.db import connect

class DatabaseTest(unittest.TestCase):
    def test_schema(self):
        with tempfile.TemporaryDirectory() as d:
            with connect(Path(d)/"test.sqlite") as db:
                self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0],1)
                db.execute("INSERT INTO source VALUES ('test','https://example.org',NULL,NULL)")
                self.assertEqual(db.execute("SELECT count(*) FROM source").fetchone()[0],1)

if __name__ == "__main__":
    unittest.main()
