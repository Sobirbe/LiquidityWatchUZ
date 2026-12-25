from decimal import Decimal
import tempfile
import unittest
from pathlib import Path

from liquiditywatch.dashboard import load_data
from liquiditywatch.db import connect
from liquiditywatch.history_reconcile import reconcile_import


def seed_source(db, source, sha):
    db.execute("INSERT OR IGNORE INTO source(id,url) VALUES(?,?)",
               (source, f"https://cbu.uz/{source}"))
    db.execute("INSERT OR IGNORE INTO raw_file(source_id,sha256,fetched_at,path) "
               "VALUES(?,?,?,?)", (source, sha, "2026-12-25T00:00:00+00:00", "raw"))
    return db.execute("SELECT id FROM raw_file WHERE source_id=? AND sha256=?",
                      (source, sha)).fetchone()[0]


def import_cells(db, source, sha, reporting_end, cells):
    rid = seed_source(db, source, sha)
    return reconcile_import(
        db, source_id=source, raw_id=rid, source_url=f"https://cbu.uz/{source}",
        source_sha256=sha, retrieved_at="2026-12-25T00:00:00+00:00",
        reporting_end=reporting_end, cells=cells)


class HistoryReconcileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "observations.sqlite"
        self.db = connect(self.db_path)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def current(self):
        return {(p, i): v for p, i, v in self.db.execute(
            "SELECT period,indicator,value FROM historical_current")}

    def test_new_identical_reimport_is_idempotent(self):
        cells = [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100.0"))]
        first = import_cells(self.db, "bulletin_interbank_2020", "aaa", "2020-12-01", cells)
        self.db.commit()
        second = import_cells(self.db, "bulletin_interbank_2020", "aaa", "2020-12-01", cells)
        self.db.commit()
        self.assertEqual(first["counts"], {"accepted_new": 1})
        self.assertEqual(second["counts"], {"already_recorded": 1})
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM observation_revision").fetchone()[0], 1)
        self.assertEqual(self.current()[("2020-01-01", "monthly:turnover_bn_uzs")], "100.0")

    def test_newer_revision_accepted_and_old_preserved(self):
        import_cells(self.db, "bulletin_interbank_2020", "aaa", "2020-12-01",
                     [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100.0"))])
        audit = import_cells(self.db, "bulletin_interbank_2021", "bbb", "2021-12-01",
                             [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("101.5"))])
        self.db.commit()
        self.assertEqual(audit["counts"], {"revised_accepted": 1})
        self.assertEqual(self.current()[("2020-01-01", "monthly:turnover_bn_uzs")], "101.5")
        rows = self.db.execute(
            "SELECT original_value,revised_value,source_url,source_sha256,"
            "reporting_end,retrieved_at,validation_status,revision_reason "
            "FROM observation_revision ORDER BY id").fetchall()
        self.assertEqual(rows[0][0], None)
        self.assertEqual(rows[0][1], "100.0")
        self.assertEqual(rows[1][:2], ("100.0", "101.5"))
        self.assertTrue(rows[1][2].startswith("https://cbu.uz/"))
        self.assertEqual(rows[1][3], "bbb")
        self.assertEqual(rows[1][6], "revised_accepted")
        self.assertIn("Newer official edition", rows[1][7])

    def test_missing_in_new_edition_is_preserved(self):
        import_cells(self.db, "bulletin_interbank_2020", "aaa", "2020-12-01", [
            ("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100")),
            ("2020-02-01", "monthly:turnover_bn_uzs", Decimal("110")),
        ])
        audit = import_cells(self.db, "bulletin_interbank_workbook_2026_06", "ccc",
                             "2026-06-01",
                             [("2020-02-01", "monthly:turnover_bn_uzs", Decimal("110"))])
        self.db.commit()
        self.assertEqual(audit["missing_preserved_cells"], 1)
        self.assertEqual(len(self.current()), 2)

    def test_same_edition_conflict_quarantined_and_older_superseded(self):
        import_cells(self.db, "bulletin_interbank_2021", "bbb", "2021-12-01",
                     [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100"))])
        conflict = import_cells(self.db, "bulletin_interbank_2021", "ddd", "2021-12-01",
                                [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("999"))])
        older = import_cells(self.db, "bulletin_interbank_2020", "aaa", "2020-12-01",
                             [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("50"))])
        self.db.commit()
        self.assertEqual(conflict["counts"], {"quarantined_conflict": 1})
        self.assertEqual(len(conflict["conflicts"]), 1)
        self.assertEqual(older["counts"], {"superseded_older_edition": 1})
        self.assertEqual(self.current()[("2020-01-01", "monthly:turnover_bn_uzs")], "100")

    def test_rounding_compatible_workbook_preserves_print(self):
        import_cells(self.db, "bulletin_interbank_2020", "aaa", "2020-12-01",
                     [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100.0"))])
        audit = import_cells(self.db, "bulletin_interbank_workbook_2026_06", "ccc",
                             "2026-06-01",
                             [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100.04"))])
        self.db.commit()
        self.assertEqual(audit["counts"], {"rounding_compatible": 1})
        self.assertEqual(self.current()[("2020-01-01", "monthly:turnover_bn_uzs")], "100.0")
        # Materially different workbook value from newer edition is a revision.
        audit = import_cells(self.db, "bulletin_interbank_workbook_2026_09", "eee",
                             "2026-09-01",
                             [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100.6"))])
        self.db.commit()
        self.assertEqual(audit["counts"], {"revised_accepted": 1})
        self.assertEqual(self.current()[("2020-01-01", "monthly:turnover_bn_uzs")], "100.6")

    def test_failed_import_rolls_back(self):
        import_cells(self.db, "bulletin_interbank_2020", "aaa", "2020-12-01",
                     [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100"))])
        self.db.commit()
        with self.assertRaises(ValueError):
            with self.db:
                import_cells(self.db, "bulletin_interbank_2021", "bbb", "2021-12-01", [
                    ("2020-02-01", "monthly:turnover_bn_uzs", Decimal("110")),
                    ("2020-03-15", "monthly:turnover_bn_uzs", Decimal("120")),
                ])
        self.assertEqual(len(self.current()), 1)
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM observation_revision").fetchone()[0], 1)

    def test_dashboard_uses_reconciled_current_and_reports_quarantine(self):
        import_cells(self.db, "bulletin_interbank_2021", "bbb", "2021-12-01",
                     [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("100"))])
        import_cells(self.db, "bulletin_interbank_2021", "ddd", "2021-12-01",
                     [("2020-01-01", "monthly:turnover_bn_uzs", Decimal("999"))])
        self.db.commit()
        self.db.close()
        data = load_data(self.db_path)
        series = data["series"]["historical/monthly:turnover_bn_uzs"]
        self.assertEqual(series["points"], [["2020-01-01", 100.0]])
        self.assertEqual(series["conflicts"], ["2020-01-01"])
        self.db = connect(self.db_path)


if __name__ == "__main__":
    unittest.main()
