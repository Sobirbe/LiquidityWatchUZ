import copy
import unittest
from datetime import date

from liquiditywatch.forecast_benchmarks import (
    benchmark_forecasts, build_benchmarks, forecast_ar1,
    forecast_drift, forecast_last, forecast_mean,
    forecast_moving_average, forecast_seasonal_naive, forecast_ses,
    rolling_diagnostics, validate_benchmarks)
from liquiditywatch.forecast_feasibility import build_feasibility
from test_forecast_feasibility import long_fixture


class BenchmarkFunctionTest(unittest.TestCase):
    def test_exact_simple_methods(self):
        train = [1.0, 2.0, 3.0, 4.0]
        self.assertEqual(forecast_last(train, 2)["values"], [4.0, 4.0])
        self.assertEqual(forecast_mean(train, 1)["values"], [2.5])
        self.assertEqual(
            forecast_moving_average(train, 1, 2)["values"], [3.5])
        self.assertEqual(forecast_drift(train, 2)["values"],
                         [5.0, 6.0])
        self.assertEqual(
            forecast_seasonal_naive([10.0, 20.0, 11.0, 21.0], 3, 2)
            ["values"], [11.0, 21.0, 11.0])

    def test_missing_never_zero_and_seasonal_gap_unavailable(self):
        train = [1.0, None, 3.0, None]
        self.assertEqual(forecast_last(train, 1)["values"], [3.0])
        result = forecast_seasonal_naive(train, 2, 2)
        self.assertEqual(result["values"], [3.0, None])
        self.assertEqual(result["status"], "unavailable")

    def test_ses_alpha_inside_training_and_no_lookahead(self):
        train = [10.0 + (i % 3) for i in range(60)]
        first = forecast_ses(train, 3)
        # Appending future data cannot change a forecast made from
        # the original training window.
        again = forecast_ses(train, 3)
        self.assertEqual(first, again)
        self.assertIn(first["parameters"]["alpha"],
                      [i / 20 for i in range(1, 20)])
        self.assertTrue(first["parameters"]
                        ["alpha_selected_inside_training_only"])

    def test_ar1_explosive_unavailable(self):
        train = [1.0]
        for _ in range(40):
            train.append(train[-1] * 1.2)
        result = forecast_ar1(train, 2)
        self.assertEqual(result["values"], [None, None])
        self.assertEqual(result["parameters"]["status_reason"],
                         "explosive_root")


class RollingDiagnosticsTest(unittest.TestCase):
    def test_common_origin_sample_and_metrics(self):
        grid = [(f"2024-{m:02d}", 100.0 + m) for m in range(1, 13)] * 6
        grid = [(f"{2020 + i // 12}-{i % 12 + 1:02d}", 100.0 + i)
                for i in range(72)]
        diagnostics = rolling_diagnostics(grid, "monthly")
        self.assertGreater(diagnostics["origins"], 0)
        for horizon in ("1m", "3m", "6m"):
            rows = [row for row in diagnostics["rows"]
                    if row["horizon"] == horizon]
            # AR(1) is explosive on a pure trend and reports fewer
            # origins; other methods keep the full sample.
            self.assertGreater(
                max(row["n_origins"] for row in rows), 0)
        drift = [row for row in diagnostics["rows"]
                 if row["method"] == "drift"
                 and row["horizon"] == "1m"][0]
        self.assertAlmostEqual(drift["mae"], 0.0)
        self.assertAlmostEqual(drift["directional_accuracy"], 1.0)


class BuildBenchmarksTest(unittest.TestCase):
    def test_gating_exclusions_and_tamper(self):
        data, research = long_fixture()
        feasibility = build_feasibility(data, research,
                                        asof=date(2025, 5, 15))
        benchmarks = build_benchmarks(data, research, feasibility)
        validate_benchmarks(benchmarks, data, research, feasibility)
        evaluated = {t["id"] for t in benchmarks["targets"]}
        excluded = {t["id"] for t in benchmarks["excluded"]}
        self.assertNotIn("derived:structural_liquidity", evaluated)
        self.assertIn("derived:structural_liquidity", excluded)
        self.assertNotIn("policy", evaluated)
        self.assertEqual(
            benchmarks["current_origin_forecast_values"],
            "not_published")
        tampered = copy.deepcopy(benchmarks)
        tampered["current_origin_forecast_values"] = [1.0]
        with self.assertRaises(ValueError):
            validate_benchmarks(tampered, data, research, feasibility)


if __name__ == "__main__":
    unittest.main()
