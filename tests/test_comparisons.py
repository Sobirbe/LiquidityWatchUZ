import copy
import unittest

from liquiditywatch.comparisons import (
    build_comparisons, catalogue, compare, extract,
    policy_change_months, validate_comparisons)


def fixture():
    daily = [f"2024-01-{day:02d}" for day in range(1, 13)]
    series = {
        "uzonia/daily:rate": {"source": "https://cbu.uz/uzonia",
            "points": [[d, 13.0 + i / 10] for i, d in enumerate(daily)]},
        "aggregate_liquidity/daily:correspondent": {
            "source": "https://cbu.uz/agg",
            "points": [[d, 20000.0 + 100 * i]
                       for i, d in enumerate(daily)]},
        "aggregate_liquidity/daily:reserve_deviation": {
            "source": "https://cbu.uz/agg",
            "points": [[d, 2000.0] for d in daily]},
        "aggregate_liquidity/daily:absorption": {
            "source": "https://cbu.uz/agg",
            "points": [[d, 9000.0] for d in daily]},
        "aggregate_liquidity/daily:provision": {
            "source": "https://cbu.uz/agg",
            "points": [[d, 1000.0 if i < 10 else None]
                       for i, d in enumerate(daily)]},
        "interbank_deposits/daily:overnight": {
            "source": "https://cbu.uz/dep",
            "points": [[d, 500.0 + i] for i, d in enumerate(daily)]},
        "historical/monthly:turnover_bn_uzs": {
            "source": "https://cbu.uz/statistics/",
            "points": [[f"2024-{m:02d}-01", 1000.0 * m]
                       for m in range(1, 13)]},
        "historical/monthly:weighted_rate_percent": {
            "source": "https://cbu.uz/statistics/",
            "points": [[f"2024-{m:02d}-01", 12.0 + m / 10]
                       for m in range(1, 13)]},
        "historical/monthly:outstanding_bn_uzs": {
            "source": "https://cbu.uz/statistics/",
            "points": [[f"2024-{m:02d}-01", 5000.0 + 10 * m]
                       for m in range(1, 13)]},
    }
    reviews = []
    for quarter, structural, turnover in (
            ("2025-Q1", 20.6, 100.0), ("2025-Q2", 40.0, 120.0),
            ("2025-Q3", 87.3, 150.0)):
        reviews.append({"quarter": quarter,
                        "indicator": "structural_liquidity",
                        "measure_type": "quarterly_average_stock",
                        "value": structural, "unit": "trillion UZS",
                        "page": 4, "source": "https://cbu.uz/r#page=4"})
        reviews.append({"quarter": quarter,
                        "indicator": "interbank_turnover_total",
                        "measure_type": "cumulative_quarterly_flow",
                        "value": turnover, "unit": "trillion UZS",
                        "page": 6, "source": "https://cbu.uz/r#page=6"})
        reviews.append({"quarter": quarter,
                        "indicator": "concentration_borrow_top3",
                        "measure_type": "quarterly_average_share",
                        "value": 63.0, "unit": "percent",
                        "page": 12, "source": "https://cbu.uz/r#page=12"})
    factors = [
        {"id": "monetary_base_stock", "frequency": "monthly",
         "unit": "trillion UZS", "measure_type": "published_date_stock",
         "class": "observed_stock"},
        {"id": "currency_in_circulation_stock", "frequency": "monthly",
         "unit": "trillion UZS", "measure_type": "published_date_stock",
         "class": "observed_stock"},
        {"id": "reserve_ratio_national_currency",
         "frequency": "interval", "unit": "percent",
         "measure_type": "effective_ratio_interval",
         "class": "parameter"},
        {"id": "budget_operations_contribution",
         "frequency": "quarterly", "unit": "trillion UZS",
         "measure_type": "cumulative_quarterly_flow",
         "class": "observed_contribution"},
    ]
    observations = []
    for month in range(1, 13):
        observations.append({
            "factor": "monetary_base_stock",
            "period": f"2024-{month:02d}-01", "value": 200.0 + month,
            "class": "observed_stock", "source": "https://cbu.uz/wb"})
        observations.append({
            "factor": "currency_in_circulation_stock",
            "period": f"2024-{month:02d}-01", "value": 50.0 + month / 2,
            "class": "observed_stock", "source": "https://cbu.uz/wb"})
    observations.append({
        "factor": "reserve_ratio_national_currency",
        "period": "2024-01-01", "end": None, "value": 4.0,
        "class": "parameter", "source": "https://cbu.uz/reserve"})
    observations.append({
        "factor": "budget_operations_contribution", "period": "2025-Q1",
        "value": 5.0, "class": "observed_contribution",
        "source": "https://cbu.uz/r#page=5"})
    data = {
        "series": series,
        "structural_liquidity": {
            "points": [[d, 10000.0 + 100 * i, "available", []]
                       for i, d in enumerate(daily)],
            "method_source": "https://cbu.uz/review#page=4"},
        "policy": {"intervals": [["2024-01-01", "2024-12-31", 14.0]],
                   "source": "https://cbu.uz/policy", "disputed": []},
        "quarterly_reviews": reviews,
        "concentration": [
            {"quarter": q, "borrow_top3": v, "lend_top3": 40.0,
             "source": "https://cbu.uz/r#page=12"}
            for q, v in (("2025-Q1", 63.0), ("2025-Q2", 61.0),
                         ("2025-Q3", 67.0))],
        "autonomous_factors": {"factors": factors,
                               "observations": observations},
    }
    research = {"remittances": {
        "unit": "USD million", "project_url": "https://example.invalid/",
        "rows": [{"period": f"2024-{m:02d}", "usd_million": 1000 + m}
                 for m in range(1, 13)]}}
    return data, research


class CompareTest(unittest.TestCase):
    def test_transforms_and_association(self):
        a = {f"2024-01-{d:02d}": float(d) for d in range(1, 13)}
        b = {f"2024-01-{d:02d}": float(d * d) for d in range(1, 13)}
        index = compare([a, b], "index100")
        self.assertEqual(index["matched_n"], 12)
        self.assertEqual(index["transformed"][0][:3], [100.0, 200.0, 300.0])
        self.assertEqual(index["pairs"][0]["spearman"], 1.0)
        self.assertAlmostEqual(index["pairs"][0]["pearson"], 0.97348,
                               places=4)
        zscore = compare([a, b], "zscore")
        self.assertAlmostEqual(zscore["parameters"][0]["mean"], 6.5)
        self.assertAlmostEqual(
            sum(zscore["transformed"][0]) / 12, 0.0, places=9)
        standardised = compare([a, b], "standardised")
        self.assertEqual(standardised["transformed"][0][0], 0.0)
        self.assertEqual(standardised["transformed"][0][-1], 1.0)
        level = compare([a, b], "level")
        self.assertEqual(level["transformed"][1][-1], 144.0)

    def test_matched_intersection_and_guards(self):
        a = {"2024-01": 1.0, "2024-02": -2.0, "2024-03": 3.0}
        b = {"2024-02": 2.0, "2024-03": 4.0, "2024-04": 5.0}
        result = compare([a, b], "index100")
        self.assertEqual(result["matched_periods"],
                         ["2024-02", "2024-03"])
        self.assertEqual(result["status"], "index_base_not_positive")
        self.assertIsNone(result["transformed"])
        self.assertIsNone(result["pairs"][0]["pearson"])
        self.assertEqual(result["pairs"][0]["status"],
                         "insufficient_matched_observations")
        self.assertEqual(result["coverage"][0]["matched_share_of_numeric"],
                         round(2 / 3, 6))
        with self.assertRaises(ValueError):
            compare([a], "level")
        with self.assertRaises(ValueError):
            compare([a, b], "dual_axis")
        flat = compare([{f"2024-{m:02d}": 1.0 for m in range(1, 13)},
                        {f"2024-{m:02d}": float(m)
                         for m in range(1, 13)}], "zscore")
        self.assertEqual(flat["status"], "zero_variance")
        self.assertIsNone(flat["pairs"][0]["pearson"])


class CatalogueTest(unittest.TestCase):
    def test_frequencies_classes_and_unavailable(self):
        data, research = fixture()
        comparisons = build_comparisons(data, research)
        validate_comparisons(comparisons, data, research)
        by_id = {e["id"]: e for e in comparisons["series"]}
        self.assertEqual(by_id["uzonia/daily:rate"]["frequency"], "daily")
        self.assertEqual(
            by_id["interbank_deposits/daily:overnight"]
            ["measure_class"], "flow")
        self.assertEqual(
            by_id["aggregate_liquidity/daily:correspondent"]
            ["measure_class"], "stock")
        self.assertEqual(by_id["remittances"]["unit"], "USD million")
        self.assertEqual(
            by_id["factor:monetary_base_stock"]["frequency"], "monthly")
        self.assertEqual(
            by_id["factor:reserve_ratio_national_currency"]
            ["frequency"], "daily")
        # Quarterly factor duplicates the review layer; review
        # concentration duplicates the reviewed CSV.  Neither is
        # offered twice.
        self.assertNotIn("factor:budget_operations_contribution", by_id)
        self.assertNotIn(
            "review:concentration_borrow_top3:quarterly_average_share",
            by_id)
        unavailable = {r["id"] for r in comparisons["unavailable"]}
        self.assertIn("unavailable:corridor_bounds", unavailable)
        self.assertIn("unavailable:inflation_cpi", unavailable)
        self.assertIn("unavailable:exchange_rate", unavailable)
        self.assertIn("unavailable:bank_loans_total", unavailable)
        for row in comparisons["unavailable"]:
            for lang in ("uz", "en", "ru"):
                self.assertTrue(row["names"][lang])
                self.assertTrue(row["reason"][lang])
        self.assertIn("association, not a causal effect",
                      comparisons["disclaimer"])

    def test_extraction_rules(self):
        data, research = fixture()
        entries = {e["id"]: e for e in catalogue(data, research)}
        policy_monthly = extract(
            data, research, entries["derived:policy_monthly_mean"])
        self.assertEqual(len(policy_monthly), 12)
        self.assertEqual(policy_monthly["2024-06"], 14.0)
        spread = extract(
            data, research, entries["derived:uzonia_policy_spread"])
        self.assertAlmostEqual(spread["2024-01-01"], -1.0)
        provision = extract(
            data, research,
            entries["aggregate_liquidity/daily:provision"])
        self.assertEqual(len(provision), 10)  # blanks stay missing
        reserve = extract(
            data, research,
            entries["factor:reserve_ratio_national_currency"])
        self.assertEqual(reserve["2024-01-12"], 4.0)

    def test_defaults_matched_stats(self):
        data, research = fixture()
        comparisons = build_comparisons(data, research)
        daily = comparisons["defaults"]["daily"]
        self.assertEqual(daily["matched_n"], 12)
        self.assertEqual(daily["status"], "available")
        monthly = comparisons["defaults"]["monthly"]
        self.assertEqual(monthly["matched_n"], 12)
        self.assertIsNotNone(monthly["pairs"][0]["pearson"])
        quarterly = comparisons["defaults"]["quarterly"]
        self.assertEqual(quarterly["matched_n"], 3)
        # Seven-quarter review layer: no coefficient below n=8.
        self.assertTrue(all(p["pearson"] is None
                            for p in quarterly["pairs"]))

    def test_policy_change_months_constant_policy(self):
        data, research = fixture()
        # Policy flat at 14% through 2024; deposit rate Jan-Dec.
        # Changes exist Feb-Dec for both series, none nonzero.
        expected = {"matched_n": 11, "nonzero_n": 0,
                    "first": "2024-02", "last": "2024-12"}
        self.assertEqual(policy_change_months(data, research),
                         expected)
        comparisons = build_comparisons(data, research)
        self.assertEqual(
            comparisons["summary"]["policy_change_months"], expected)
        entry = next(e for e in comparisons["series"]
                     if e["id"] == "derived:policy_monthly_mean")
        self.assertEqual(entry["policy_change_months"], expected)
        self.assertTrue(validate_comparisons(
            comparisons, data, research))

    def test_policy_change_months_counts_nonzero(self):
        data, research = fixture()
        data["policy"]["intervals"] = [
            ["2024-01-01", "2024-06-30", 14.0],
            ["2024-07-01", "2024-12-31", 15.0]]
        result = policy_change_months(data, research)
        self.assertEqual(result["matched_n"], 11)
        self.assertEqual(result["nonzero_n"], 1)  # July step only
        comparisons = build_comparisons(data, research)
        self.assertEqual(
            comparisons["summary"]["policy_change_months"], result)
        self.assertTrue(validate_comparisons(
            comparisons, data, research))

    def test_tamper_and_regression_rejected(self):
        data, research = fixture()
        comparisons = build_comparisons(data, research)
        tampered = copy.deepcopy(comparisons)
        tampered["defaults"]["daily"]["matched_n"] = 999
        with self.assertRaises(ValueError):
            validate_comparisons(tampered, data, research)
        shrunk = copy.deepcopy(comparisons)
        shrunk["series"] = shrunk["series"][:1]
        with self.assertRaises(ValueError):
            validate_comparisons(comparisons, data, research,
                                 previous=comparisons | {
                                     "series": comparisons["series"] + [
                                         {"id": "gone",
                                          "status": "available"}]})


if __name__ == "__main__":
    unittest.main()
