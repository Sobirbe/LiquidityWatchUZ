import copy
import unittest

from liquiditywatch.benchmark_reconciliation import (
    build_reconciliation, summary, validate_reconciliation,
)
from liquiditywatch.structural_liquidity import build_daily_series


def fixture():
    # 2026-Q2 published days: two certified, one blank provision.
    rows = {
        "2026-03-31": (21000.0, 1800.0, 70000.0, 0.0),
        "2026-04-01": (21000.0, 1800.0, 73500.0, 500.0),
        "2026-04-02": (21000.0, 1800.0, 73500.0, None),
        "2026-04-03": (21000.0, 1800.0, 73500.0, 500.0),
    }
    series = {
        f"aggregate_liquidity/daily:{name}": {
            "points": [[day, values[index]] for day, values in rows.items()],
            "source": "https://cbu.uz/example",
        }
        for index, name in enumerate(
            ("correspondent", "reserve_deviation", "absorption",
             "provision"))
    }
    structural = build_daily_series(rows, quarantined_dates=["2026-04-06"])
    reviews = [{
        "quarter": "2026-Q2", "indicator": "structural_liquidity",
        "measure_type": "quarterly_average_stock", "value": 74.8,
        "unit": "trillion UZS", "page": 4,
        "source": "https://cbu.uz/review.pdf#page=4", "sha256": "abc",
    }, {
        "quarter": "2026-Q2", "indicator": "excess_correspondent_liquidity",
        "measure_type": "quarterly_average_stock", "value": 1.8,
        "unit": "trillion UZS", "page": 4,
        "source": "https://cbu.uz/review.pdf#page=4", "sha256": "abc",
    }, {
        "quarter": "2026-Q2", "indicator": "net_monetary_policy_position",
        "measure_type": "quarterly_average_stock", "value": 73.0,
        "unit": "trillion UZS", "page": 8,
        "source": "https://cbu.uz/review.pdf#page=8", "sha256": "abc",
    }]
    return series, structural, reviews


class ReconciliationTest(unittest.TestCase):
    def test_methods_coverage_and_criteria(self):
        series, structural, reviews = fixture()
        result = build_reconciliation(series, structural, reviews)
        quarter = result["quarters"][0]
        self.assertEqual(quarter["published_days"], 3)
        self.assertEqual(quarter["quarantined_days"], 1)
        self.assertEqual(quarter["calendar_days"], 91)
        methods = quarter["methods"]
        # Certified: 2 of 3 published days -> below 90% floor.
        certified = methods["certified_available_day_mean"]
        self.assertAlmostEqual(certified["value_trillion_uzs"], 74.8)
        self.assertEqual(certified["status"], "unavailable")
        self.assertIsNone(certified["difference_trillion_uzs"])
        # Conditional blank-as-zero: (74.8 + 75.3 + 74.8) / 3.
        conditional = methods["conditional_published_day_mean"]
        self.assertAlmostEqual(conditional["value_trillion_uzs"],
                               224.9 / 3)
        self.assertEqual(conditional["status"], "close")
        # Component-implied uses numeric provision mean only.
        component = methods["component_implied_mean"]
        self.assertAlmostEqual(component["value_trillion_uzs"], 74.8)
        self.assertEqual(component["status"], "reconciled")
        # Weekday denominator is far from a quarterly average stock.
        self.assertEqual(
            methods["conditional_weekday_denominator"]["status"],
            "unresolved")
        self.assertEqual(quarter["official_component_sum_trillion_uzs"],
                         74.8)
        self.assertEqual(
            quarter["official_component_sum_difference_trillion_uzs"], 0.0)
        sensitivity = quarter["blank_provision_sensitivity"]
        self.assertEqual(sensitivity["blank_provision_days"], 1)
        self.assertAlmostEqual(
            sensitivity["implied_blank_provision_published_day_mean"], 0.5)
        self.assertEqual(result["summary"]["quarters"], 1)
        self.assertEqual(summary(result)["quarters"][0]["quarter"],
                         "2026-Q2")

    def test_calendar_carry_forward_covers_every_day(self):
        series, structural, reviews = fixture()
        result = build_reconciliation(series, structural, reviews)
        carry = result["quarters"][0]["methods"][
            "calendar_carry_forward_conditional"]
        self.assertEqual(carry["count"], 91)
        self.assertEqual(carry["denominator"], 91)
        # Last conditional value 74.8 carried to quarter end.
        self.assertGreater(carry["value_trillion_uzs"], 74.8)
        self.assertLess(carry["value_trillion_uzs"], 74.9)

    def test_validate_recomputes_and_rejects_tamper_and_regression(self):
        series, structural, reviews = fixture()
        result = build_reconciliation(series, structural, reviews)
        self.assertTrue(validate_reconciliation(
            result, series, structural, reviews))
        tampered = copy.deepcopy(result)
        tampered["quarters"][0]["official_benchmark_trillion_uzs"] = 1.0
        with self.assertRaises(ValueError):
            validate_reconciliation(tampered, series, structural, reviews)
        previous = {"structural_reconciliation": {
            "quarters": [{"quarter": "2026-Q3"}]}}
        with self.assertRaises(ValueError):
            validate_reconciliation(
                result, series, structural, reviews, previous)

    def test_no_benchmark_quarter_is_skipped_not_fabricated(self):
        series, structural, _reviews = fixture()
        result = build_reconciliation(series, structural, [])
        self.assertEqual(result["quarters"], [])
        self.assertEqual(result["summary"]["quarters"], 0)
        self.assertIsNone(result["summary"]["latest"])


if __name__ == "__main__":
    unittest.main()
