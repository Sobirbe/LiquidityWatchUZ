import copy
import unittest

from liquiditywatch.liquidity_decomposition import (
    autonomous_account, build_decomposition, build_waterfall,
    daily_waterfall, decompose_identity_change,
    summary, validate_decomposition,
)
from liquiditywatch.structural_liquidity import build_daily_series


def obs(factor, period, value, klass="observed_contribution"):
    return {"factor": factor, "period": period, "value": value,
            "class": klass,
            "signed_liquidity_contribution":
                value if klass == "observed_contribution" else None,
            "source": "https://cbu.uz/review.pdf#page=5", "page": 5}


def fixture():
    rows = {
        "2026-03-31": (21000.0, 1800.0, 70000.0, 0.0),
        "2026-06-30": (21800.0, 1000.0, 86000.0, 500.0),
        "2026-07-01": (21800.0, 1000.0, 86000.0, None),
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
    structural = build_daily_series(rows)
    reviews = []
    for quarter, values in (
            ("2026-Q1", {"structural_liquidity": 55.4,
                         "net_monetary_policy_position": 55.4,
                         "reserve_averaging_requirement": 17.9}),
            ("2026-Q2", {"structural_liquidity": 74.4,
                         "excess_correspondent_liquidity": 1.8,
                         "net_monetary_policy_position": 72.6,
                         "correspondent_balances": 21.0,
                         "reserve_averaging_requirement": 19.0}),
            ("2026-Q3", {"structural_liquidity": 87.3,
                         "excess_correspondent_liquidity": 1.0,
                         "net_monetary_policy_position": 86.0,
                         "correspondent_balances": 21.8,
                         "reserve_averaging_requirement": 20.6})):
        for indicator, value in values.items():
            reviews.append({
                "quarter": quarter, "indicator": indicator,
                "measure_type": "quarterly_average_stock", "value": value,
                "unit": "trillion UZS", "page": 4,
                "source": "https://cbu.uz/review.pdf#page=4",
                "sha256": "abc"})
    autonomous = {"observations": [
        obs("budget_operations_contribution", "2026-Q2", 33.4),
        obs("treasury_single_account_contribution", "2026-Q2", 33.4),
        obs("ufrd_contribution", "2026-Q2", -0.6),
        obs("agricultural_fund_contribution", "2026-Q2", 0.6),
        obs("cash_circulation_contribution", "2026-Q2", 5.6),
        obs("government_securities_issuance", "2026-Q2", 9.4,
            klass="observed_flow"),
        obs("budget_operations_contribution", "2026-Q3", 10.8),
        obs("treasury_single_account_contribution", "2026-Q3", 10.4),
        obs("cash_circulation_contribution", "2026-Q3", -0.2),
    ]}
    return series, structural, reviews, autonomous


class DecompositionTests(unittest.TestCase):
    def test_pure_identity_change_signs_and_residual(self):
        result = decompose_identity_change(
            {"C": 25, "R": 20, "A": 80, "P": 5},
            {"C": 15, "R": 20, "A": 2, "P": 10},
            official_change=-93)
        self.assertEqual(result["contributions_trillion_uzs"],
                         {"C": -10.0, "R": 0.0, "A": -78.0, "P": -5.0})
        self.assertEqual(result["total_trillion_uzs"], -93.0)
        self.assertEqual(result["residual_trillion_uzs"], 0.0)
        with self.assertRaises(ValueError):
            decompose_identity_change({"C": 1}, {"C": 2, "R": 1, "A": 1,
                                                 "P": 1})

    def test_double_count_and_class_guards(self):
        with self.assertRaises(ValueError):
            autonomous_account([
                obs("budget_operations_contribution", "2026-Q2", 33.4),
                obs("treasury_single_account_contribution", "2026-Q2",
                    33.4)])
        with self.assertRaises(ValueError):
            autonomous_account([
                obs("government_securities_issuance", "2026-Q2", 9.4,
                    klass="observed_flow")])
        with self.assertRaises(ValueError):
            autonomous_account([
                obs("cash_circulation_contribution", "2026-Q2", 5.6),
                obs("cash_circulation_contribution", "2026-Q2", 5.6)])

    def test_build_layers_residuals_and_completeness(self):
        series, structural, reviews, autonomous = fixture()
        dec = build_decomposition(series, structural, reviews, autonomous)
        q2, q3 = dec["quarters"][1], dec["quarters"][2]
        # Excess missing in Q1: identity change unavailable, not zero.
        self.assertIsNone(q2["change"]["identity_residual_trillion_uzs"])
        self.assertEqual(q2["change"]["status"], "unavailable_component")
        self.assertAlmostEqual(q2["change"]["dL_trillion_uzs"], 19.0)
        # Q3: 12.9 - (-0.8) - 13.4 = +0.3 official inconsistency.
        self.assertAlmostEqual(
            q3["change"]["identity_residual_trillion_uzs"], 0.3)
        self.assertEqual(q3["change"]["status"],
                         "official_inconsistency_unresolved")
        self.assertAlmostEqual(q3["change"]["dC_trillion_uzs"], 0.8)
        self.assertAlmostEqual(
            q3["change"]["minus_dR_contribution_trillion_uzs"], -1.6)
        # Budget components memo only: identified = 33.4 + 5.6.
        account = q2["autonomous_account"]
        self.assertAlmostEqual(account["identified_total_trillion_uzs"],
                               39.0)
        self.assertAlmostEqual(
            account["budget_total_minus_components_trillion_uzs"], 0.0)
        self.assertEqual(account["completeness"]
                         ["named_signed_factors_present"], 2)
        unavailable = {row["factor"]
                       for row in account["unavailable_signed_factors"]}
        self.assertIn("government_securities_net_impact", unavailable)
        self.assertIn("fx_interventions_signed_flow", unavailable)
        self.assertAlmostEqual(
            account["residual_vs_average_change_trillion_uzs"], -20.0)
        # Certified endpoints exact; blank-provision day not an endpoint.
        pairs = dec["daily_endpoint_decompositions"]
        self.assertTrue(pairs)
        for pair in pairs:
            self.assertAlmostEqual(pair["residual_trillion_uzs"], 0.0,
                                   places=9)
            self.assertNotEqual(pair["end_date"], "2026-07-01")
        latest = pairs[0]
        self.assertEqual((latest["start_date"], latest["end_date"]),
                         ("2026-03-31", "2026-06-30"))
        self.assertAlmostEqual(latest["change_trillion_uzs"],
                               (1000 + 86000 - 500
                                - (1800 + 70000)) / 1000)
        self.assertEqual(summary(dec)["summary"]["latest_quarter"],
                         "2026-Q3")

    def test_waterfall_cumulative_unavailable_and_memo(self):
        wf = build_waterfall(
            "quarterly_identity", "2026-Q2", 74.4,
            [{"id": "d_excess", "value_trillion_uzs": -0.8},
             {"id": "d_net", "value_trillion_uzs": 13.4},
             {"id": "identity_residual", "kind": "residual",
              "value_trillion_uzs": 0.3,
              "status": "official_inconsistency_unresolved"},
             {"id": "fx", "kind": "unavailable_memo",
              "value_trillion_uzs": None}],
            "2026-Q3", 87.3, "official_inconsistency_unresolved")
        self.assertTrue(wf["bridge_complete"])
        self.assertAlmostEqual(
            wf["steps"][1]["cumulative_after_trillion_uzs"], 87.0)
        self.assertIsNone(wf["steps"][3]["cumulative_after_trillion_uzs"])
        self.assertAlmostEqual(wf["end_difference_trillion_uzs"], 0.0)
        broken = build_waterfall(
            "quarterly_identity", "2025-Q4", 32.0,
            [{"id": "d_excess", "value_trillion_uzs": None},
             {"id": "d_net", "value_trillion_uzs": 25.4},
             {"id": "identity_residual", "kind": "residual",
              "value_trillion_uzs": None}],
            "2026-Q1", 55.4, "unavailable_component")
        self.assertFalse(broken["bridge_complete"])
        self.assertIsNone(broken["explained_end_trillion_uzs"])
        # Unavailable is not zero: later cumulative stays unknown.
        self.assertIsNone(
            broken["steps"][1]["cumulative_after_trillion_uzs"])
        series, structural, reviews, autonomous = fixture()
        dec = build_decomposition(series, structural, reviews, autonomous)
        self.assertEqual(dec["schema"], 2)
        self.assertEqual(len(dec["certified_daily_stocks"]), 2)
        q3 = dec["quarters"][2]["waterfalls"]["quarterly_identity"]
        self.assertAlmostEqual(q3["end"]["value_trillion_uzs"], 87.3)
        stocks = {row["date"]: row
                  for row in dec["certified_daily_stocks"]}
        daily = daily_waterfall(stocks, "2026-03-31", "2026-06-30")
        self.assertTrue(daily["bridge_complete"])
        self.assertAlmostEqual(daily["end_difference_trillion_uzs"], 0.0)
        with self.assertRaises(ValueError):
            daily_waterfall(stocks, "2026-03-31", "2026-07-01")
        with self.assertRaises(ValueError):
            daily_waterfall(stocks, "2026-06-30", "2026-03-31")

    def test_validate_tamper_and_regression(self):
        series, structural, reviews, autonomous = fixture()
        dec = build_decomposition(series, structural, reviews, autonomous)
        self.assertTrue(validate_decomposition(
            dec, series, structural, reviews, autonomous))
        tampered = copy.deepcopy(dec)
        tampered["quarters"][2]["autonomous_account"][
            "identified_total_trillion_uzs"] = 999
        with self.assertRaises(ValueError):
            validate_decomposition(tampered, series, structural, reviews,
                                   autonomous)
        previous = {"liquidity_decomposition": {
            "quarters": [{"quarter": "2026-Q4"}]}}
        with self.assertRaises(ValueError):
            validate_decomposition(dec, series, structural, reviews,
                                   autonomous, previous)


if __name__ == "__main__":
    unittest.main()
