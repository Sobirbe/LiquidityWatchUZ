from datetime import date
import unittest

from liquiditywatch.indicator_registry import (
    build_registry, business_day_age, completed_quarters_behind,
    freshness_status, month_age, validate_registry,
)


def fixture(today="2026-12-25"):
    series = {
        "uzonia/daily:rate": {"source": "https://cbu.uz/uzonia",
                              "points": [["2026-12-24", 14.0]]},
        "aggregate_liquidity/daily:correspondent": {
            "source": "https://cbu.uz/liquidity", "points": [["2026-12-24", 100.0]]},
        "aggregate_liquidity/daily:reserve_deviation": {
            "source": "https://cbu.uz/liquidity", "points": [["2026-12-24", 5.0]]},
        "historical/monthly:turnover_bn_uzs": {
            "source": "https://cbu.uz/en/statistics/",
            "points": [["2026-06-01", 10.0]]},
    }
    data = {
        "series": series,
        "policy": {"intervals": [["2025-03-24", "2026-12-25", 14.0]],
                   "source": "https://cbu.uz/policy.xlsx", "disputed": []},
        "concentration": [{"quarter": "2026-Q3", "borrow_top3": 66.0,
                           "lend_top3": 46.0, "source": "https://cbu.uz/r.pdf#page=3"}],
        "quarterly_reviews": [
            {"quarter": "2026-Q3", "indicator": "structural_liquidity",
             "measure_type": "quarterly_average_stock", "unit": "trillion UZS",
             "value": 87.3, "source": "https://cbu.uz/r.pdf#page=4", "page": 4},
            {"quarter": "2025-Q2", "indicator": "gold_purchases",
             "measure_type": "cumulative_quarterly_flow", "unit": "trillion UZS",
             "value": 1.0, "source": "https://cbu.uz/old.pdf#page=5", "page": 5},
        ],
    }
    meta = {"generated_at": f"{today}T06:00:00+00:00",
            "history": {"workbook": {"status": "validated"}},
            "liquidity_reviews": {"status": "validated"}}
    research = {"remittances": {
        "indicator": "Inward transfers", "project_url": "https://remitwatch-uz.fly.dev/",
        "unit": "USD million",
        "rows": [{"period": "2026-09", "usd_million": 1924}]}}
    return data, meta, research


class FreshnessRuleTest(unittest.TestCase):
    def test_daily_weekend_and_lag_boundaries(self):
        friday = date(2026, 12, 18)
        self.assertEqual(business_day_age(friday, date(2026, 12, 21)), 1)  # Monday
        self.assertEqual(freshness_status("daily", 1), "current")
        self.assertEqual(freshness_status("daily", 2), "awaiting_publication")
        self.assertEqual(freshness_status("daily", 3), "awaiting_publication")
        self.assertEqual(freshness_status("daily", 4), "delayed")

    def test_monthly_and_interval_boundaries(self):
        self.assertEqual(month_age(date(2026, 6, 1), date(2026, 12, 25)), 6)
        self.assertEqual(freshness_status("monthly_bulletin", 4), "current")
        self.assertEqual(freshness_status("monthly_bulletin", 9), "awaiting_publication")
        self.assertEqual(freshness_status("monthly_bulletin", 10), "delayed")
        self.assertEqual(freshness_status("monthly_remittance", 3), "current")
        self.assertEqual(freshness_status("interval", 0), "current")
        self.assertEqual(freshness_status("interval", 10), "awaiting_publication")
        self.assertEqual(freshness_status("interval", 11), "delayed")

    def test_quarterly_not_stale_merely_because_unchanged_today(self):
        # Q3 remains current throughout Q4, awaiting during Q1, delayed after.
        self.assertEqual(completed_quarters_behind("2026-Q3", date(2026, 12, 25)), 0)
        self.assertEqual(completed_quarters_behind("2026-Q3", date(2027, 3, 31)), 1)
        self.assertEqual(completed_quarters_behind("2026-Q3", date(2027, 4, 1)), 2)
        self.assertEqual(freshness_status("quarterly", 0), "current")
        self.assertEqual(freshness_status("quarterly", 1), "awaiting_publication")
        self.assertEqual(freshness_status("quarterly", 2), "delayed")

    def test_source_unavailable_vs_delayed_and_explicit_flags(self):
        self.assertEqual(freshness_status("daily", 99, source_status="unavailable"),
                         "source_unavailable")
        self.assertEqual(freshness_status("daily", 99), "delayed")
        self.assertEqual(freshness_status("daily", 0, explicit_status="under_review"),
                         "under_review")
        self.assertEqual(freshness_status("daily", 0, explicit_status="discontinued"),
                         "discontinued")
        # No flag, no invented under-review/discontinued status.
        self.assertNotIn(freshness_status("quarterly", 99),
                         ("under_review", "discontinued"))


class RegistryBuildTest(unittest.TestCase):
    def test_registry_complete_statuses_names_dependencies(self):
        data, meta, research = fixture()
        registry = build_registry(data, meta, research, today=date(2026, 12, 25))
        by_id = {entry["id"]: entry for entry in registry["indicators"]}
        self.assertEqual(registry["summary"]["indicators"], 12)
        self.assertEqual(by_id["uzonia/daily:rate"]["freshness"]["status"], "current")
        self.assertEqual(by_id["historical/monthly:turnover_bn_uzs"]["freshness"]["status"],
                         "awaiting_publication")
        self.assertEqual(by_id["borrow_top3"]["freshness"]["status"], "current")
        self.assertEqual(by_id["policy"]["freshness"]["status"], "current")
        self.assertEqual(by_id["remittances"]["freshness"]["status"], "current")
        # Sparse narrative field: awaiting, never delayed/discontinued.
        gold = by_id["review:gold_purchases:cumulative_quarterly_flow"]
        self.assertEqual(gold["freshness"]["status"], "awaiting_publication")
        self.assertEqual(gold["validation_status"], "validated_sparse_narrative")
        # Multilingual names: central dictionary (B19) fills review and
        # derived uz/ru; no missing slots in the fixture registry.
        self.assertEqual(by_id["uzonia/daily:rate"]["names"]["ru"], "UZONIA")
        self.assertEqual(gold["name_missing"], [])
        self.assertIn("Oltin xaridlari", gold["names"]["uz"])
        self.assertIn("Покупки золота", gold["names"]["ru"])
        self.assertEqual(registry["summary"]["names_missing"], 0)
        # Derived dependencies explicit.
        spread = by_id["derived:uzonia_policy_spread"]
        self.assertEqual(spread["dependencies"], ["uzonia/daily:rate", "policy"])
        self.assertEqual(spread["freshness"]["status"], "current")
        # Every entry carries the full contract and labelled lag basis.
        for entry in registry["indicators"]:
            self.assertEqual(entry["expected_publication_lag"]["basis"],
                             "operational_threshold_not_official_deadline")
            self.assertIn("latest_successful_retrieval", entry)
            self.assertIn("revision_policy", entry)
            self.assertIn("coverage", entry)

    def test_structural_liquidity_derived_entry(self):
        from liquiditywatch.structural_liquidity import build_daily_series
        data, meta, research = fixture()
        for name, value in (("absorption", 80.0), ("provision", None)):
            data["series"][f"aggregate_liquidity/daily:{name}"] = {
                "source": "https://cbu.uz/liquidity",
                "points": [["2026-12-24", value]]}
        data["structural_liquidity"] = build_daily_series(
            {"2026-12-24": (100.0, 5.0, 80.0, None)})
        registry = build_registry(data, meta, research, today=date(2026, 12, 25))
        entry = {e["id"]: e for e in registry["indicators"]}[
            "derived:structural_liquidity"]
        self.assertEqual(entry["freshness"]["status"], "under_review")
        self.assertEqual(entry["coverage"]["numeric"], 0)
        self.assertEqual(entry["coverage"]["missing"], 1)
        self.assertIsNone(entry["latest_observation"])
        self.assertEqual(len(entry["dependencies"]), 4)
        self.assertEqual(entry["name_missing"], [])
        self.assertIn("blank provision", entry["definition"])

    def test_source_unavailable_preserves_latest_observation(self):
        data, meta, research = fixture()
        meta["liquidity_reviews"] = {"status": "unavailable"}
        meta["history"] = {"workbook": {"status": "unavailable"}}
        registry = build_registry(data, meta, research, today=date(2026, 12, 25))
        by_id = {entry["id"]: entry for entry in registry["indicators"]}
        review = by_id["review:structural_liquidity:quarterly_average_stock"]
        self.assertEqual(review["freshness"]["status"], "source_unavailable")
        self.assertEqual(review["latest_observation"], "2026-Q3")
        monthly = by_id["historical/monthly:turnover_bn_uzs"]
        self.assertEqual(monthly["freshness"]["status"], "source_unavailable")
        self.assertEqual(monthly["latest_observation"], "2026-06-01")

    def test_completeness_rejects_missing_and_phantom(self):
        data, meta, research = fixture()
        registry = build_registry(data, meta, research, today=date(2026, 12, 25))
        broken = {**registry, "indicators": registry["indicators"][:-1]}
        broken["summary"] = registry["summary"]
        with self.assertRaisesRegex(ValueError, "completeness|summary"):
            validate_registry(broken, data, research)
        phantom = {**registry, "indicators": registry["indicators"] + [
            {**registry["indicators"][0], "id": "phantom"}]}
        with self.assertRaisesRegex(ValueError, "completeness|summary"):
            validate_registry(phantom, data, research)


if __name__ == "__main__":
    unittest.main()
