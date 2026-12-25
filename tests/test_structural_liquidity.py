from decimal import Decimal
import unittest

from liquiditywatch.structural_liquidity import (
    StockObservation, build_daily_series, compute_structural_liquidity,
    derive_reserve_requirement, validate_structural,
)

DAY = "2026-06-30"


def stock(role, value, **kwargs):
    kwargs.setdefault("unit", "trillion UZS")
    return StockObservation(role=role, day=DAY,
                            value=None if value is None else Decimal(value),
                            **kwargs)


class IdentityTest(unittest.TestCase):
    def test_synthetic_cases_trillion_uzs(self):
        cases = [
            ((25, 20, 80, 5), Decimal(80)),
            ((15, 20, 2, 10), Decimal(-13)),
            ((20, 20, 5, 5), Decimal(0)),
            ((25, 20, 0, 0), Decimal(5)),
        ]
        for (c, r, a, p), expected in cases:
            result = compute_structural_liquidity(
                stock("C", c), stock("R", r), stock("A", a), stock("P", p))
            self.assertEqual(result["status"], "available")
            self.assertEqual(result["value"], expected)
            self.assertEqual(result["inputs"]["P"]["sign"], -1)

    def test_missing_provision_unavailable_never_zero(self):
        result = compute_structural_liquidity(
            stock("C", 25), stock("R", 20), stock("A", 80), stock("P", None))
        self.assertIsNone(result["value"])
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["reasons"], ["p_missing"])

    def test_quarantined_and_under_review_inputs_unavailable(self):
        for status in ("quarantined", "under_review"):
            result = compute_structural_liquidity(
                stock("C", 25), stock("R", 20), stock("A", 80),
                stock("P", 5, status=status))
            self.assertIsNone(result["value"])
            self.assertEqual(result["reasons"], [f"p_{status}"])

    def test_incompatible_inputs_rejected(self):
        base = [stock("C", 25), stock("R", 20), stock("A", 80), stock("P", 5)]
        variants = [
            [base[0], base[1], base[2],
             StockObservation(role="P", day="2026-07-01", value=Decimal(5),
                              unit="trillion UZS")],
            [base[0], base[1], base[2], stock("P", 5, unit="billion UZS")],
            [base[0], base[1], base[2], stock("P", 5, currency="USD")],
            [base[0], base[1], base[2],
             stock("P", 5, stock_flow="flow",
                   measure_type="daily_turnover_flow")],
            [base[0], base[1], base[2], stock("P", -5)],
        ]
        for variant in variants:
            with self.assertRaises(ValueError):
                compute_structural_liquidity(*variant)


class DeriveRequirementTest(unittest.TestCase):
    def test_r_derived_from_c_and_deviation(self):
        c = stock("C", 21)
        deviation = StockObservation(
            role="C_minus_R", day=DAY, value=Decimal("1.8"),
            unit="trillion UZS", measure_type="deviation_stock")
        r = derive_reserve_requirement(c, deviation)
        self.assertEqual(r.value, Decimal("19.2"))
        self.assertEqual(r.status, "derived_validated")
        self.assertIn("R = C - (C - R)", r.derivation)

    def test_deviation_equals_balance_quarantined(self):
        deviation = StockObservation(
            role="C_minus_R", day=DAY, value=Decimal(21),
            unit="trillion UZS", measure_type="deviation_stock")
        r = derive_reserve_requirement(stock("C", 21), deviation)
        self.assertIsNone(r.value)
        self.assertEqual(r.status, "quarantined")

    def test_negative_deviation_and_missing_propagate(self):
        deviation = StockObservation(
            role="C_minus_R", day=DAY, value=Decimal("-2"),
            unit="trillion UZS", measure_type="deviation_stock")
        self.assertEqual(
            derive_reserve_requirement(stock("C", 15), deviation).value,
            Decimal(17))
        missing = StockObservation(
            role="C_minus_R", day=DAY, value=None,
            unit="trillion UZS", measure_type="deviation_stock")
        r = derive_reserve_requirement(stock("C", 15), missing)
        self.assertIsNone(r.value)
        self.assertEqual(r.status, "validated")


class DailySeriesTest(unittest.TestCase):
    def test_sparse_series_coverage_and_latest(self):
        rows = {
            "2026-06-29": (Decimal(21000), Decimal(1800),
                            Decimal(73500), None),
            "2026-06-30": (Decimal(21000), Decimal(1800),
                            Decimal(73500), Decimal(500)),
            "2026-07-01": (Decimal(20000), Decimal(-1000),
                            Decimal(70000), Decimal(0)),
        }
        structural = build_daily_series(
            rows, quarantined_dates=["2026-06-28"])
        points = {point[0]: point for point in structural["points"]}
        self.assertEqual(points["2026-06-28"][3], ["source_row_quarantined"])
        self.assertIsNone(points["2026-06-29"][1])
        self.assertEqual(points["2026-06-29"][3], ["p_missing"])
        self.assertEqual(points["2026-06-30"][1], 74800.0)
        self.assertEqual(points["2026-07-01"][1], 69000.0)
        coverage = structural["coverage"]
        self.assertEqual((coverage["observations"], coverage["numeric"],
                          coverage["missing"]), (4, 2, 2))
        self.assertEqual(coverage["by_quarter"]["2026-Q2"]["numeric"], 1)
        self.assertEqual(coverage["missing_reasons"]["p_missing"], 1)
        self.assertEqual(structural["latest_available"]["date"], "2026-07-01")
        self.assertEqual(structural["latest_available"]["value_trillion_uzs"],
                         69.0)
        self.assertEqual(structural["conditional_proxy"]["status"],
                         "experimental_uncertified")

    def test_validate_recomputes_from_snapshot_series(self):
        rows = {"2026-06-30": (21000.0, 1800.0, 73500.0, None)}
        structural = build_daily_series(rows)
        series = {
            f"aggregate_liquidity/daily:{name}": {
                "points": [["2026-06-30", value]]}
            for name, value in zip(
                ("correspondent", "reserve_deviation", "absorption",
                 "provision"), rows["2026-06-30"])}
        self.assertTrue(validate_structural(structural, series))
        tampered = {**structural,
                    "points": [["2026-06-30", 75300.0, "available", []]]}
        with self.assertRaises(ValueError):
            validate_structural(tampered, series)


if __name__ == "__main__":
    unittest.main()
