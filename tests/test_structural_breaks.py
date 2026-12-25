import copy
from datetime import date
from pathlib import Path
import unittest

from liquiditywatch.structural_breaks import (
    build_structural_breaks, summary, validate_structural_breaks,
)

TODAY = date(2026, 12, 25)


def payload():
    return build_structural_breaks(TODAY)


def all_ids(p):
    return {i for b in p["breaks"] for i in b["affected_indicators"]}


class StructuralBreakTests(unittest.TestCase):
    def test_registry_validates_and_covers_required_topics(self):
        p = payload()
        result = validate_structural_breaks(p, all_ids(p), today=TODAY)
        self.assertEqual(result["breaks"], 19)
        categories = {b["category"] for b in p["breaks"]}
        self.assertTrue({
            "fx_regime", "monetary_framework", "policy_rate",
            "interest_rate_corridor", "benchmark_rate",
            "reserve_requirements", "banking_reform",
            "monetary_instruments", "statistical_publication",
        } <= categories)
        by_id = {b["id"]: b for b in p["breaks"]}
        self.assertEqual(by_id["uzonia_repo_base_2025"]["effective_date"],
                         "2025-08-01")
        self.assertEqual(by_id["uzonia_repo_base_2025"]["announced_date"],
                         "2025-07-25")
        self.assertTrue(by_id["uzonia_repo_base_2025"]["model_use"]["dummy"])
        self.assertEqual(by_id["cbuss_launch_2026"]["date_precision"], "month")
        self.assertEqual(by_id["cbuss_launch_2026"]["effective_date"], "2026-09")

    def test_future_break_never_realised_or_dummy(self):
        p = payload()
        scheduled = [b for b in p["breaks"] if b["status"] == "scheduled"]
        self.assertEqual([b["id"] for b in scheduled],
                         ["reserve_base_expansion_completion_2030"])
        self.assertFalse(scheduled[0]["model_use"]["dummy"])
        bad = copy.deepcopy(p)
        for b in bad["breaks"]:
            if b["status"] == "scheduled":
                b["status"] = "realised"
        bad["summary"] = summary(bad)
        with self.assertRaises(ValueError):
            validate_structural_breaks(bad, all_ids(bad), today=TODAY)

    def test_date_precision_and_unresolved_corridor(self):
        p = payload()
        by_id = {b["id"]: b for b in p["breaks"]}
        corridor = by_id["corridor_introduction_unresolved"]
        self.assertIsNone(corridor["effective_date"])
        self.assertFalse(corridor["model_use"]["annotation"])
        bad = copy.deepcopy(p)
        for b in bad["breaks"]:
            if b["id"] == "cbuss_launch_2026":
                b["effective_date"] = "2026-09-01"  # month precision promoted
        bad["summary"] = summary(bad)
        with self.assertRaises(ValueError):
            validate_structural_breaks(bad, all_ids(bad), today=TODAY)

    def test_affected_ids_and_sources_checked(self):
        p = payload()
        with self.assertRaises(ValueError):
            validate_structural_breaks(p, all_ids(p) - {"policy"}, today=TODAY)
        bad = copy.deepcopy(p)
        bad["breaks"][0]["source"]["url"] = "https://example.com/decree"
        with self.assertRaises(ValueError):
            validate_structural_breaks(bad, all_ids(bad), today=TODAY)
        for b in p["breaks"]:
            self.assertRegex(b["source"]["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(b["source"]["retrieved_at"], "2026-12-25")
            for lang in ("uz", "en", "ru"):
                self.assertTrue(b["title"][lang])
                self.assertTrue(b["description"][lang])

    def test_coverage_regression_rejected(self):
        p = payload()
        smaller = copy.deepcopy(p)
        smaller["breaks"] = smaller["breaks"][:-1]
        smaller["summary"] = summary(smaller)
        with self.assertRaises(ValueError):
            validate_structural_breaks(smaller, all_ids(smaller),
                                       previous=p, today=TODAY)

    def test_dashboard_annotations_timeline_and_download(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Institutional breaks", "Institutsional o‘zgarishlar",
                     "Институциональные изменения", "breakMarks",
                     "LiquidityWatch-structural-breaks.csv",
                     "structural_breaks", "breakText"):
            self.assertIn(text, html)


if __name__ == "__main__":
    unittest.main()
