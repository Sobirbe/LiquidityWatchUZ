import copy
import json
import unittest
from pathlib import Path

from liquiditywatch.programme4 import (
    build_programme4, summary, turnover_diagnostics, validate_programme4,
    vintage_archive,
)

SNAPSHOT = Path("/tmp/lw-b25-snapshot.json")


def genuine():
    if not SNAPSHOT.exists():
        raise unittest.SkipTest("genuine snapshot fixture not present")
    return json.loads(SNAPSHOT.read_text())


class Programme4Test(unittest.TestCase):
    def test_indicator_audit_covers_registry_without_threshold_change(self):
        data = genuine()
        meta = dict(data["release"]); meta["release_id"] = "test"
        section = build_programme4(data, data, meta)
        audit = section["indicator_audit"]
        self.assertEqual(audit["summary"]["audited"], 96)
        self.assertEqual(audit["summary"]["by_freshness_status"],
                         {"current": 52, "awaiting_publication": 25,
                          "under_review": 11, "source_unavailable": 8})
        self.assertFalse(audit["summary"]["freshness_thresholds_changed"])
        for row in audit["indicators"]:
            self.assertTrue(row["refresh_mechanism"])
            self.assertTrue(row["economic_relevance"])

    def test_turnover_discrepancy_reproduced_and_duplicates_flagged(self):
        diag = turnover_diagnostics(genuine())
        by_q = {r["quarter"]: r for r in diag["quarters"]}
        self.assertEqual(by_q["2026-Q2"]["calculated_trillion_uzs"], 169.126)
        self.assertEqual(by_q["2026-Q2"]["difference_trillion_uzs"], -5.874)
        self.assertEqual(by_q["2026-Q3"]["difference_trillion_uzs"], -0.0271)
        self.assertFalse(by_q["2026-Q2"]["certified"])
        self.assertEqual(len(diag["identical_deposit_repo_days"]), 8)
        self.assertIn("2026-06-23", diag["identical_deposit_repo_days"])

    def test_vintage_archive_prospective_and_revision_detected(self):
        data = genuine()
        meta = {"release_id": "r1", "generated_at": "2026-12-26T00:00:00+00:00"}
        first = vintage_archive(data, data, meta)
        self.assertEqual(first["summary"]["records"], 0)
        changed = copy.deepcopy(data)
        key = "uzonia/daily:rate"
        changed["series"][key]["points"][-1][1] += 0.5
        changed["series"][key]["points"].append(["2026-12-25", 13.7])
        baseline = copy.deepcopy(data)
        baseline["programme4"] = {"vintages": first}
        second = vintage_archive(changed, baseline, meta)
        kinds = sorted(r["kind"] for r in second["records"])
        self.assertEqual(kinds, ["first_seen", "revised"])
        for record in second["records"]:
            self.assertIsNone(record["publication_date"])
            self.assertEqual(record["release_id"], "r1")

    def test_forecast_performance_and_intelligence_unavailable_explicit(self):
        data = genuine()
        meta = dict(data["release"]); meta["release_id"] = "test"
        section = build_programme4(data, data, meta)
        perf = section["forecast_performance"]
        self.assertEqual(perf["summary"]["forecast_cells_archived"], 6)
        self.assertTrue(perf["summary"]["failures_published"])
        self.assertIn("reconstructed_real_time", perf["evaluation_bases"])
        intel = section["monetary_intelligence"]
        self.assertIsNone(intel["composite_score"])
        self.assertEqual(len(intel["unavailable"]), 1)  # P5 superseded four
        for row in intel["unavailable"]:
            self.assertEqual(row["status"], "unavailable")
            self.assertTrue(row["missing_input"])
        validate_programme4(section, data, data, meta)
        self.assertEqual(summary(section)["indicators_audited"], 96)

    def test_corroborated_zero_narrow_and_labelled(self):
        data = genuine(); meta = dict(data["release"]); meta["release_id"] = "t"
        cz = build_programme4(data, data, meta)["corroborated_zero"]
        self.assertEqual(cz["summary"]["derived_zero_days"], 63)
        self.assertFalse(cz["summary"]["blanket_blank_equals_zero"])
        self.assertFalse(cz["summary"]["certified_series_changed"])
        for row in cz["rows"]:
            self.assertEqual(row["provision_status"], "derived_corroborated_zero")
            self.assertTrue("2026-04-08" <= row["date"] <= "2026-05-31"
                            or "2026-07-08" <= row["date"] <= "2026-08-31")

    def test_tamper_rejected(self):
        data = genuine()
        meta = dict(data["release"]); meta["release_id"] = "test"
        section = build_programme4(data, data, meta)
        section["monthly_coverage"]["monthly_last"] = "2026-12-01"
        with self.assertRaises(ValueError):
            validate_programme4(section, data, data, meta)


if __name__ == "__main__":
    unittest.main()
