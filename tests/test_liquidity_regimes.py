import copy
import unittest

from liquiditywatch.liquidity_regimes import (
    build_regimes, classify, validate_regimes)


def fixture():
    # 12 certified days in 2024-01 (absorption-led), 2 in 2024-02
    # (insufficient), none in 2024-03 (unavailable).
    points, excess, absorption, provision, uzonia = [], [], [], [], []
    for day in range(1, 13):
        date = f"2024-01-{day:02d}"
        points.append([date, 10000.0, "available", []])
        excess.append([date, 2000.0]); absorption.append([date, 9000.0])
        provision.append([date, 1000.0]); uzonia.append([date, 14.6])
    for day in (1, 2):
        date = f"2024-02-{day:02d}"
        points.append([date, 10000.0, "available", []])
        excess.append([date, 2000.0]); absorption.append([date, 9000.0])
        provision.append([date, 1000.0]); uzonia.append([date, 13.0])
    for day in range(3, 13):
        points.append([f"2024-02-{day:02d}", None, "unavailable",
                       ["p_missing"]])
    points.append(["2024-03-01", None, "unavailable", ["p_missing"]])
    return {
        "series": {
            "aggregate_liquidity/daily:reserve_deviation":
                {"source": "x", "points": excess},
            "aggregate_liquidity/daily:absorption":
                {"source": "x", "points": absorption},
            "aggregate_liquidity/daily:provision":
                {"source": "x", "points": provision},
            "uzonia/daily:rate": {"source": "x", "points": uzonia},
        },
        "structural_liquidity": {"points": points},
        "policy": {"intervals": [["2024-01-01", "2024-12-31", 14.0]]},
        "quarterly_reviews": [
            {"quarter": "2025-Q1", "indicator": "structural_liquidity",
             "value": 20.6, "source": "https://cbu.uz/x#page=4"},
            {"quarter": "2025-Q1",
             "indicator": "excess_correspondent_liquidity", "value": 3.5,
             "source": "https://cbu.uz/x#page=4"},
            {"quarter": "2026-Q1", "indicator": "structural_liquidity",
             "value": 55.4, "source": "https://cbu.uz/y#page=5"},
        ],
        "concentration": [
            {"quarter": "2025-Q1", "borrow_top3": 63.0, "lend_top3": 38.0},
            {"quarter": "2026-Q1", "borrow_top3": 81.0, "lend_top3": 50.0},
        ],
        "structural_breaks": {"breaks": []},
    }


class ClassifyTest(unittest.TestCase):
    def test_thresholds_and_composition(self):
        self.assertEqual(classify(-3, -1, -2), "deficit")
        self.assertEqual(classify(2, 1, 1), "near_balanced")
        self.assertEqual(classify(-2, -1, -1), "near_balanced")
        self.assertEqual(classify(10, 2, 8), "surplus_absorption_led")
        self.assertEqual(classify(10, 8, 2), "surplus_excess_led")
        self.assertEqual(classify(10, -1, 11), "surplus_offsetting")
        self.assertEqual(classify(10, 11, -1), "surplus_offsetting")
        self.assertIsNone(classify(None, 1, 1))

    def test_component_sum_guard(self):
        with self.assertRaises(ValueError):
            classify(10, 1, 1)


class BuildTest(unittest.TestCase):
    def test_layers_gaps_and_pressure(self):
        regimes = build_regimes(fixture())
        validate_regimes(regimes, fixture())
        monthly = {r["period"]: r for r in regimes["monthly"]}
        self.assertEqual(monthly["2024-01"]["regime"],
                         "surplus_absorption_led")
        self.assertEqual(monthly["2024-01"]["spread_pressure_share"], 1.0)
        self.assertEqual(monthly["2024-02"]["regime"],
                         "insufficient_coverage")
        self.assertEqual(monthly["2024-03"]["regime"], "unavailable")
        self.assertIsNone(monthly["2024-03"]["mean_L_trillion_uzs"])
        quarterly = {r["quarter"]: r for r in regimes["quarterly"]}
        self.assertEqual(quarterly["2025-Q1"]["regime"],
                         "surplus_absorption_led")
        self.assertFalse(quarterly["2025-Q1"]["concentration_pressure"])
        self.assertEqual(quarterly["2026-Q1"]["regime"],
                         "composition_unavailable")
        self.assertEqual(quarterly["2026-Q1"]["level_state"], "surplus")
        self.assertTrue(quarterly["2026-Q1"]["concentration_pressure"])
        self.assertIn("not an official CBU assessment",
                      regimes["disclaimer"])

    def test_sensitivity_bands(self):
        regimes = build_regimes(fixture())
        bands = [s["band_trillion_uzs"] for s in regimes["sensitivity"]]
        self.assertEqual(bands, [0.0, 1.0, 2.0, 5.0])
        base = regimes["sensitivity"][2]
        self.assertEqual(base["daily_unchanged_share"], 1.0)

    def test_tamper_and_regression_rejected(self):
        data = fixture()
        regimes = build_regimes(data)
        tampered = copy.deepcopy(regimes)
        tampered["monthly"][0]["regime"] = "deficit"
        with self.assertRaises(ValueError):
            validate_regimes(tampered, data)
        shrunk = copy.deepcopy(regimes)
        shrunk["monthly"] = shrunk["monthly"][:1]
        with self.assertRaises(ValueError):
            validate_regimes(regimes, data, previous=shrunk | {
                "monthly": regimes["monthly"] + [
                    {"period": "2024-04"}]})


if __name__ == "__main__":
    unittest.main()
