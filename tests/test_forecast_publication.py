import copy
import json
import unittest
from pathlib import Path

from liquiditywatch.forecast_publication import (
    add_business_days, build_publication, validate_publication)
from liquiditywatch.indicator_registry import load_research_input

SNAPSHOT = Path("/tmp/lw-b25-snapshot.json")


class BusinessDayTest(unittest.TestCase):
    def test_steps_skip_weekends(self):
        # 2026-12-24 is a Thursday.
        self.assertEqual(add_business_days("2026-12-24", 5),
                         "2026-12-31")
        self.assertEqual(add_business_days("2026-12-24", 21),
                         "2027-01-22")


@unittest.skipUnless(SNAPSHOT.exists(), "genuine snapshot absent")
class GenuinePublicationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(SNAPSHOT.read_text())
        cls.research = load_research_input()
        cls.pub = build_publication(
            cls.data, cls.research,
            cls.data["forecast_feasibility"],
            cls.data["forecast_backtest"])

    def test_only_eligible_cells_published(self):
        self.assertEqual(self.pub["summary"]["published"], 6)
        self.assertEqual(
            {f["id"] for f in self.pub["forecasts"]},
            {"aggregate_liquidity/daily:correspondent",
             "uzonia/daily:rate",
             "derived:uzonia_policy_spread"})
        self.assertTrue(all(
            f["method_kind"] == "benchmark"
            for f in self.pub["forecasts"]))
        self.assertEqual(
            self.pub["summary"]["research_only_suppressed"], 4)
        self.assertGreaterEqual(
            self.pub["summary"]["unavailable_no_go"], 1)

    def test_bands_nested_and_labelled(self):
        for forecast in self.pub["forecasts"]:
            self.assertEqual(forecast["status"], "published")
            self.assertEqual(
                forecast["label"], "model_projection_not_official")
            self.assertLessEqual(forecast["bands"]["95"]["low"],
                                 forecast["bands"]["80"]["low"])
            self.assertLessEqual(forecast["bands"]["80"]["low"],
                                 forecast["bands"]["50"]["low"])
            self.assertLessEqual(forecast["bands"]["50"]["high"],
                                 forecast["bands"]["80"]["high"])
            self.assertLessEqual(forecast["bands"]["80"]["high"],
                                 forecast["bands"]["95"]["high"])

    def test_stale_origin_suppressed(self):
        feasibility = copy.deepcopy(
            self.data["forecast_feasibility"])
        feasibility["asof"] = "2027-02-01"
        pub = build_publication(
            self.data, self.research, feasibility,
            self.data["forecast_backtest"])
        self.assertEqual(pub["summary"]["published"], 0)
        self.assertTrue(all(
            f["status"] == "suppressed_stale_origin"
            and f["central"] is None and not f["bands"]
            for f in pub["forecasts"]))

    def test_validate_and_tamper(self):
        self.assertTrue(validate_publication(
            self.pub, self.data, self.research,
            self.data["forecast_feasibility"],
            self.data["forecast_backtest"]))
        tampered = copy.deepcopy(self.pub)
        tampered["forecasts"][0]["central"] += 1
        with self.assertRaises(ValueError):
            validate_publication(
                tampered, self.data, self.research,
                self.data["forecast_feasibility"],
                self.data["forecast_backtest"])


class TemplateTest(unittest.TestCase):
    def test_panel_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("publicationPanel", "publicationTable",
                     "publicationCsv", "publicationChart",
                     "Forecast (model projection)",
                     "Prognoz (model proyeksiyasi)",
                     "Прогноз (модельная проекция)",
                     "appendForecastPublication"):
            self.assertIn(text, html)


if __name__ == "__main__":
    unittest.main()
