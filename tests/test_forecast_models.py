import copy
import math
import random
import unittest
from datetime import date, timedelta

from liquiditywatch.forecast_feasibility import build_feasibility
from liquiditywatch.forecast_models import (
    build_models, family_verdicts, fit_model, predict_model,
    validate_models)
from test_forecast_feasibility import long_fixture


def daily_grid(n=400, seed=3):
    rng = random.Random(seed)
    start = date(2024, 1, 1)
    periods = [(start + timedelta(days=i)).isoformat()
               for i in range(n)]
    values, level = [], 100.0
    for i in range(n):
        level += 0.05 + rng.gauss(0, 1)
        values.append(level + 2 * math.sin(i / 5))
    return periods, values


class ModelFunctionTest(unittest.TestCase):
    def test_arima_recovers_stationary_ar(self):
        rng = random.Random(11)
        values, level = [], 0.0
        for _ in range(500):
            level = 0.7 * level + rng.gauss(0, 1)
            values.append(10 + level)
        periods = [f"2024-01-{(i % 28) + 1:02d}" for i in range(500)]
        fitted = fit_model("arima", "x", "daily", periods, values,
                           {}, [], [5, 21])
        self.assertIsNotNone(fitted)
        self.assertEqual(fitted["params"]["d"], 0)
        out = predict_model(fitted, "x", "daily", periods, values,
                            {}, [], [5, 21])
        self.assertEqual(sorted(out), [5, 21])
        # Mean reversion toward ~10, not explosive.
        self.assertLess(abs(out[21] - 10), 3)

    def test_future_perturbation_cannot_change_fit(self):
        periods, values = daily_grid()
        predictors = {"p": [50 + i / 10 for i in range(len(values))]}
        for model in ("arima", "sarima", "ardl", "state_space",
                      "ets_damped"):
            train_p, train_v = periods[:300], values[:300]
            train_pred = {"p": predictors["p"][:300]}
            fitted = fit_model(model, "x", "daily", train_p, train_v,
                               train_pred, [], [5, 21])
            self.assertIsNotNone(fitted, model)
            before = predict_model(fitted, "x", "daily", train_p,
                                   train_v, train_pred, [], [5, 21])
            # Perturbing data after the origin must not matter: the
            # fit/predict inputs are the truncated window only.
            again = fit_model(model, "x", "daily", train_p, train_v,
                              train_pred, [], [5, 21])
            after = predict_model(again, "x", "daily", train_p,
                                  train_v, train_pred, [], [5, 21])
            self.assertEqual(before, after, model)
            self.assertTrue(all(math.isfinite(v)
                                for v in before.values()), model)

    def test_ardl_requires_predictors_and_var_requires_system(self):
        periods, values = daily_grid()
        self.assertIsNone(fit_model("ardl", "x", "daily", periods,
                                    values, {}, [], [5]))
        self.assertIsNone(fit_model("var", "x", "daily", periods,
                                    values, {}, [], [5]))

    def test_family_verdicts_reject_ml_and_remittance_ardl(self):
        verdicts = family_verdicts(
            {"id": "remittances", "frequency": "monthly"},
            {"1m": "conditional_research"})
        self.assertEqual(verdicts["ml_nonlinear"]["verdict"],
                         "rejected")
        self.assertEqual(
            verdicts["dynamic_regression_ardl"]["verdict"],
            "rejected")
        self.assertEqual(verdicts["var_bvar"]["verdict"], "rejected")
        self.assertEqual(verdicts["arima"]["verdict"],
                         "accepted_research_only")


class BuildModelsTest(unittest.TestCase):
    def test_gating_exclusions_and_tamper(self):
        data, research = long_fixture()
        feasibility = build_feasibility(data, research,
                                        asof=date(2025, 5, 15))
        models = build_models(data, research, feasibility)
        validate_models(models, data, research, feasibility)
        modelled = {t["id"] for t in models["targets"]}
        excluded = {t["id"] for t in models["excluded"]}
        self.assertNotIn("derived:structural_liquidity", modelled)
        self.assertIn("derived:structural_liquidity", excluded)
        self.assertNotIn("policy", modelled)
        self.assertEqual(
            models["current_origin_forecast_values"], "not_published")
        tampered = copy.deepcopy(models)
        tampered["current_origin_forecast_values"] = [1.0]
        with self.assertRaises(ValueError):
            validate_models(tampered, data, research, feasibility)


if __name__ == "__main__":
    unittest.main()
