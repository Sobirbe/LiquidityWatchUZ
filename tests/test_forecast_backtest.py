import copy
import math
import random
import unittest
from datetime import date, timedelta

from liquiditywatch.forecast_backtest import (
    _dm_test, _selection, backtest_target, build_backtest,
    validate_backtest)
from liquiditywatch.forecast_feasibility import build_feasibility
from test_forecast_feasibility import long_fixture


def monthly_series(n=96, seed=5):
    rng = random.Random(seed)
    periods = [f"{2018 + i // 12}-{i % 12 + 1:02d}"
               for i in range(n)]
    values, level = [], 100.0
    for i in range(n):
        level += 0.3 + rng.gauss(0, 1)
        values.append(level + 3 * math.sin(2 * math.pi * i / 12))
    return periods, values


class BacktestEngineTest(unittest.TestCase):
    def test_origins_chronological_and_metrics_present(self):
        periods, values = monthly_series()
        result = backtest_target("remittances", "monthly", periods,
                                 values, {}, [])
        self.assertGreater(len(result["origins"]), 40)
        self.assertEqual(result["origins"],
                         sorted(result["origins"]))
        rows = result["records"][("moving_average", "1m")]
        self.assertTrue(rows)
        for row in rows:
            self.assertAlmostEqual(
                row["error"], row["forecast"] - row["actual"])

    def test_future_perturbation_invariance(self):
        # Forecasts at origins up to T must not change when data
        # after T+horizon is perturbed: no look-ahead.
        periods, values = monthly_series()
        base = backtest_target("remittances", "monthly", periods,
                               values, {}, [])
        perturbed = list(values)
        for i in range(80, len(perturbed)):
            perturbed[i] = perturbed[i] * 3 + 500
        again = backtest_target("remittances", "monthly", periods,
                                perturbed, {}, [])
        for key, rows in base["records"].items():
            horizon_step = {"1m": 1, "3m": 3, "6m": 6}[key[1]]
            early = [r for r in rows
                     if r["origin_index"] + horizon_step < 80]
            early_again = [r for r in again["records"][key]
                           if r["origin_index"] + horizon_step < 80]
            self.assertEqual(
                [(r["origin"], r["forecast"]) for r in early],
                [(r["origin"], r["forecast"]) for r in early_again],
                key)

    def test_intervals_use_only_known_past_errors(self):
        periods, values = monthly_series(n=120)
        result = backtest_target("remittances", "monthly", periods,
                                 values, {}, [])
        rows = result["records"][("last", "6m")]
        with_intervals = [r for r in rows if r["intervals"]]
        self.assertTrue(with_intervals)
        # First interval needs 30 errors known by the origin; each
        # 6m error is known 6 origins later, so it cannot appear
        # before origin index min_train+30+6.
        first = with_intervals[0]
        self.assertGreaterEqual(first["origin_index"], 70)
        for row in with_intervals:
            low, high = row["intervals"][80]
            self.assertLessEqual(low, high)


class SelectionRuleTest(unittest.TestCase):
    def test_complex_model_must_beat_benchmark_materially(self):
        weak = {"n_common": 80, "mae_ratio": 0.99,
                "rmse_ratio": 0.99, "half_mae_ratios": [0.99, 0.99],
                "dm": {"p_value": 0.01}}
        selected, reason = _selection(weak, None)
        self.assertFalse(selected)
        self.assertEqual(reason, "mae_improvement_below_3pct")
        strong = {"n_common": 80, "mae_ratio": 0.90,
                  "rmse_ratio": 0.95,
                  "half_mae_ratios": [0.92, 0.88],
                  "dm": {"p_value": 0.03}}
        selected, _ = _selection(strong, None)
        self.assertTrue(selected)
        unstable = {**strong, "half_mae_ratios": [0.80, 1.20]}
        selected, reason = _selection(unstable, None)
        self.assertFalse(selected)
        self.assertEqual(reason, "unstable_across_halves")

    def test_dm_detects_clear_superiority(self):
        rng = random.Random(2)
        diff = [-1.0 + rng.gauss(0, 0.5) for _ in range(80)]
        result = _dm_test(diff, step=5, stride=5)
        self.assertLess(result["p_value"], 0.01)
        self.assertIsNone(_dm_test(diff[:10], step=5, stride=5))


class BuildBacktestTest(unittest.TestCase):
    def test_gating_exclusions_and_tamper(self):
        data, research = long_fixture()
        feasibility = build_feasibility(data, research,
                                        asof=date(2025, 5, 15))
        backtest = build_backtest(data, research, feasibility)
        validate_backtest(backtest, data, research, feasibility)
        evaluated = {t["id"] for t in backtest["targets"]}
        excluded = {t["id"] for t in backtest["excluded"]}
        self.assertNotIn("derived:structural_liquidity", evaluated)
        self.assertIn("derived:structural_liquidity", excluded)
        self.assertEqual(
            backtest["current_origin_forecast_values"],
            "not_published")
        for target in backtest["targets"]:
            for selection in target["selections"].values():
                if selection["eligibility"] == "eligible_for_b26":
                    self.assertEqual(selection["decision"],
                                     "go_research")
        tampered = copy.deepcopy(backtest)
        tampered["current_origin_forecast_values"] = [1.0]
        with self.assertRaises(ValueError):
            validate_backtest(tampered, data, research, feasibility)


if __name__ == "__main__":
    unittest.main()
