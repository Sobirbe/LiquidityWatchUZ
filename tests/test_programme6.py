import copy
import json
import unittest

from liquiditywatch.programme6 import (
    build_programme6, summary, validate_programme6)
from test_programme5 import fixture


def p6_fixture():
    data = fixture()
    data["series"].update({
        "aggregate_liquidity/daily:reserve_deviation": {"points": [
            ["2026-12-23", 23000.0], ["2026-12-24", 23685.0]]},
        "aggregate_liquidity/daily:absorption": {"points": [
            ["2026-12-24", 89413.0]]},
    })
    data["structural_reconciliation"] = {"quarters": [
        {"quarter": "2026-Q1", "official_benchmark_trillion_uzs": 55.4,
         "status": "reconciled_provisional"},
        {"quarter": "2026-Q2", "official_benchmark_trillion_uzs": 74.4,
         "status": "unresolved"},
        {"quarter": "2026-Q3", "official_benchmark_trillion_uzs": 87.3,
         "status": "reconciled_provisional"}]}
    data["concentration"] = [{"quarter": "2026-Q3", "borrow_top3": 66.0,
                              "lend_top3": 46.0, "source": "https://cbu.uz/x"}]
    data["monthly_tables"] = {"rows": [
        {"date": f"2025-{m:02d}-01", "m2_bn_uzs": 300000.0,
         "m0_bn_uzs": 50000.0, "fx_deposits_bn_uzs": 50000.0}
        for m in range(1, 13)] + [
        {"date": "2026-12-01", "m2_bn_uzs": 479570.0,
         "m0_bn_uzs": 77012.0, "fx_deposits_bn_uzs": 74580.0}]}
    data["autonomous_factors"] = {"observations": [
        {"factor": "budget_operations_contribution", "period": q,
         "value": v} for q, v in
        (("2026-Q1", 20.0), ("2026-Q2", 33.4), ("2026-Q3", 10.8))]}
    data["forecast_publication"] = {"forecasts": [{
        "id": "uzonia/daily:rate", "horizon": "30d", "status": "published",
        "central": 13.739, "unit": "percent",
        "estimated_target_date": "2027-01-22",
        "bands": {"80": {"low": 13.264, "high": 14.24}}}]}
    return data


class Programme6Tests(unittest.TestCase):
    def test_brief_divergences_cycles(self):
        data = p6_fixture()
        section = build_programme6(data)
        self.assertTrue(validate_programme6(section, data))
        self.assertIsNone(section["composite_score"])
        brief = section["weekly_brief"]
        self.assertEqual(brief["id"], "2026-W52")
        self.assertEqual(brief["date"], "2026-12-24")
        self.assertEqual(len(brief["sections"]), 8)
        for sec in brief["sections"]:
            self.assertEqual(set(sec["title"]), {"uz", "en", "ru"})
            for claim in sec["claims"]:
                self.assertEqual(set(claim), {"uz", "en", "ru"})
                self.assertNotIn("caused", claim["en"].lower())
        dims = {d["id"]: d for d in section["dimensions"]}
        self.assertEqual(dims["level"]["value"], 87.3)
        self.assertEqual(dims["momentum"]["value"], 12.9)
        self.assertEqual(dims["momentum"]["acceleration"], -6.1)
        self.assertIn("not differenced", dims["momentum"]["basis"])
        divs = {d["id"]: d for d in section["divergences"]}
        self.assertEqual(len(divs), 6)
        for d in divs.values():
            self.assertIn(d["status"],
                          ("flagged", "not_flagged", "indeterminate"))
            self.assertIn("half_thresholds", d["sensitivity"])
            self.assertTrue(d["thresholds"])
        cycles = {c["id"]: c for c in section["cycles"]}
        self.assertEqual(cycles["external"]["status"], "indeterminate")
        self.assertIn("missing_input", cycles["external"])
        self.assertEqual(len(section["unavailable_cycles"]), 5)
        self.assertEqual(summary(section)["brief_id"], "2026-W52")

    def test_brief_outlook_only_published_cells(self):
        data = p6_fixture()
        data["forecast_publication"]["forecasts"].append({
            "id": "aggregate_liquidity/daily:correspondent",
            "horizon": "7d", "status": "suppressed_level_shift",
            "central": None, "unit": "billion UZS",
            "estimated_target_date": "2026-12-31", "bands": {}})
        section = build_programme6(data)
        self.assertTrue(validate_programme6(section, data))
        outlook = next(sec for sec in
                       section["weekly_brief"]["sections"]
                       if sec["id"] == "outlook")
        self.assertEqual(len(outlook["claims"]), 1)
        self.assertIn("UZONIA", outlook["claims"][0]["uz"])
        dims = {d["id"]: d for d in section["dimensions"]}
        self.assertEqual(dims["outlook"]["published_cells"], 1)

    def test_archive_appends_and_tamper_rejected(self):
        data = p6_fixture()
        first = build_programme6(data)
        second = build_programme6(data, first)
        # Same week: archive replaces, never duplicates.
        self.assertEqual(len(second["brief_archive"]), 1)
        older = copy.deepcopy(first)
        older["weekly_brief"] = dict(older["weekly_brief"],
                                     id="2026-W51")
        older["brief_archive"] = [older["weekly_brief"]]
        merged = build_programme6(data, older)
        self.assertEqual([b["id"] for b in merged["brief_archive"]],
                         ["2026-W51", "2026-W52"])
        self.assertTrue(validate_programme6(merged, data, older))
        bad = copy.deepcopy(merged)
        bad["divergences"][0]["status"] = "flagged"
        with self.assertRaises(ValueError):
            validate_programme6(bad, data, older)

    def test_candidate_package_json_round_trip_with_baseline_archive(self):
        # Regression: release run 29 failed in public_monitor
        # check_bundle because cycle points were tuples at build time
        # and lists after the candidate snapshot.json round-trip, so
        # exact recompute raised "Programme6 section mismatch".
        data = p6_fixture()
        baseline = build_programme6(data)
        older = copy.deepcopy(baseline)
        older["weekly_brief"] = dict(older["weekly_brief"],
                                     id="2026-W51")
        older["brief_archive"] = [older["weekly_brief"]]
        # Baseline as read back from the previous published snapshot.
        previous = json.loads(json.dumps(older))
        section = build_programme6(data, previous)
        candidate = copy.deepcopy(data)
        candidate["programme6"] = section
        candidate = json.loads(json.dumps(candidate))
        published = candidate["programme6"]
        self.assertEqual([b["id"] for b in published["brief_archive"]],
                         ["2026-W51", "2026-W52"])
        for cycle in published["cycles"]:
            for point in cycle["points"]:
                self.assertIsInstance(point, list)
        # Release validation path: previous is the baseline section.
        self.assertTrue(validate_programme6(published, candidate,
                                            previous))
        # Public-monitor path: previous archive is archive[:-1].
        archive = published["brief_archive"]
        self.assertTrue(validate_programme6(
            published, candidate, {"brief_archive": archive[:-1]}))
        # Validation is not weakened: tampering still rejected.
        bad = copy.deepcopy(published)
        bad["cycles"][0]["points"][0][1] += 1
        with self.assertRaises(ValueError):
            validate_programme6(bad, candidate,
                                {"brief_archive": archive[:-1]})

    def test_indeterminate_when_data_missing(self):
        section = build_programme6({"series": {}, "policy": {}})
        statuses = {d["status"] for d in section["divergences"]}
        self.assertEqual(statuses, {"indeterminate"})
        self.assertEqual(section["weekly_brief"]["id"], "undated")


if __name__ == "__main__":
    unittest.main()
