import copy
import random
import unittest
from datetime import date, timedelta

from liquiditywatch.forecast_feasibility import (
    CRITERIA, adf_test, build_feasibility, validate_feasibility)
from test_comparisons import fixture


def long_fixture():
    data, research = fixture()
    start = date(2024, 1, 1)
    days = [(start + timedelta(days=i)).isoformat()
            for i in range(500)]
    data["series"]["uzonia/daily:rate"]["points"] = [
        [d, 14.0 + ((i * 7) % 13) / 100] for i, d in enumerate(days)]
    data["series"]["aggregate_liquidity/daily:correspondent"][
        "points"] = [[d, 20000.0 + i] for i, d in enumerate(days)]
    data["series"]["aggregate_liquidity/daily:reserve_deviation"][
        "points"] = [[d, 2000.0] for d in days]
    data["series"]["aggregate_liquidity/daily:absorption"][
        "points"] = [[d, 9000.0 + i / 10] for i, d in enumerate(days)]
    # Provision blank on most days: certified L stays sparse.
    data["series"]["aggregate_liquidity/daily:provision"][
        "points"] = [[d, 1000.0 if i < 50 else None]
                     for i, d in enumerate(days)]
    data["structural_liquidity"]["points"] = [
        [d, 30000.0 + i, "available", []] if i < 50 else
        [d, None, "unavailable", ["blank_provision"]]
        for i, d in enumerate(days)]
    data["policy"] = {"intervals": [["2024-01-01", "2026-12-31", 14.0]],
                      "source": "https://cbu.uz/policy", "disputed": []}
    data["structural_breaks"] = {"breaks": [{
        "id": "uzonia_repo_base_2025", "status": "realised",
        "effective_date": "2025-08-01", "date_precision": "day",
        "affected_indicators": ["uzonia/daily:rate"],
        "model_use": {"dummy": True, "sample_split": True}}]}
    return data, research


class AdfTest(unittest.TestCase):
    def test_stationary_rejects_and_random_walk_does_not(self):
        rng = random.Random(7)
        stationary = [rng.gauss(0, 1) for _ in range(400)]
        result = adf_test(stationary)
        self.assertIsNotNone(result)
        self.assertTrue(result["reject_unit_root_5pct"])
        walk, level = [], 0.0
        for _ in range(400):
            level += rng.gauss(0, 1)
            walk.append(level)
        result = adf_test(walk)
        self.assertIsNotNone(result)
        self.assertFalse(result["reject_unit_root_5pct"])

    def test_short_or_degenerate_unavailable(self):
        self.assertIsNone(adf_test([1.0] * 100))
        self.assertIsNone(adf_test([float(i) for i in range(20)]))


class FeasibilityTest(unittest.TestCase):
    def test_decisions_and_gating(self):
        data, research = long_fixture()
        feas = build_feasibility(data, research,
                                 asof=date(2025, 5, 15))
        validate_feasibility(feas, data, research)
        by_id = {t["id"]: t for t in feas["targets"]}
        # Sparse certified L: no-go at every horizon, blank not zero.
        structural = by_id["derived:structural_liquidity"]
        self.assertEqual(structural["coverage"]["numeric"], 50)
        self.assertGreater(structural["coverage"]["missing_share"],
                           CRITERIA["missing_share_max"])
        for decision in structural["decisions"].values():
            self.assertEqual(decision["decision"], "no_go")
            self.assertEqual(decision["published_forecast"],
                             "no_go_until_b25_b26")
        self.assertEqual(
            structural["stationarity"]["adf_status"],
            "unavailable_missing_periods")
        # Seven-quarter style target in fixture: sample no-go.
        quarterly = by_id[
            "review:structural_liquidity:quarterly_average_stock"]
        for decision in quarterly["decisions"].values():
            self.assertEqual(decision["decision"], "no_go")
        # Policy is a decision variable, never a forecast target.
        for decision in by_id["policy"]["decisions"].values():
            self.assertEqual(decision["decision"],
                             "not_a_forecast_target")
        self.assertEqual(feas["published_forecast"],
                         "unavailable_no_go_until_b25_b26")
        self.assertIn("no forecast is published", feas["disclaimer"])

    def test_tamper_and_published_forecast_rejected(self):
        data, research = long_fixture()
        feas = build_feasibility(data, research,
                                 asof=date(2025, 5, 15))
        tampered = copy.deepcopy(feas)
        tampered["targets"][0]["decisions"]["7d"]["decision"] = \
            "go_research"
        with self.assertRaises(ValueError):
            validate_feasibility(tampered, data, research)
        tampered = copy.deepcopy(feas)
        tampered["published_forecast"] = "available"
        with self.assertRaises(ValueError):
            validate_feasibility(tampered, data, research)


if __name__ == "__main__":
    unittest.main()
