import copy
import json
import unittest
from pathlib import Path

from liquiditywatch.forecast_publication import (
    DISCLAIMER, SUPPRESSION, _level_shift, add_business_days,
    build_publication, validate_publication)
from liquiditywatch.indicator_registry import load_research_input

SNAPSHOT = Path("/tmp/lw-b25-snapshot.json")
if not SNAPSHOT.exists():
    SNAPSHOT = Path("/tmp/lwreview/snapshot.json")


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
        # Correspondent cells are level-shift suppressed (below);
        # UZONIA and spread publish at both horizons.
        self.assertEqual(self.pub["summary"]["published"], 4)
        self.assertEqual(
            self.pub["summary"]["suppressed_level_shift"], 2)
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

    def test_level_shift_suppresses_correspondent(self):
        correspondent = [f for f in self.pub["forecasts"]
                         if f["id"].endswith(":correspondent")]
        self.assertEqual({f["horizon"] for f in correspondent},
                         {"7d", "30d"})
        for forecast in correspondent:
            self.assertEqual(forecast["status"],
                             "suppressed_level_shift")
            self.assertIsNone(forecast["central"])
            self.assertEqual(forecast["bands"], {})
            self.assertIn("level_shift_from_last_observation",
                          forecast["suppression_reasons"])
            shift = forecast["level_shift"]
            self.assertAlmostEqual(shift["distance"], 21264.35,
                                   places=2)
            self.assertGreater(shift["mae_multiple"], 6)
            self.assertIs(shift["last_inside_band_95"], False)
        for forecast in self.pub["forecasts"]:
            if forecast["id"].endswith(":correspondent"):
                continue
            self.assertEqual(forecast["status"], "published")
            self.assertIs(
                forecast["level_shift"]["last_inside_band_95"], True)

    def test_bands_nested_and_labelled(self):
        for forecast in self.pub["forecasts"]:
            if forecast["status"] != "published":
                continue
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
        published = next(f for f in tampered["forecasts"]
                         if f["status"] == "published")
        published["central"] += 1
        with self.assertRaises(ValueError):
            validate_publication(
                tampered, self.data, self.research,
                self.data["forecast_feasibility"],
                self.data["forecast_backtest"])


class LevelShiftRuleTest(unittest.TestCase):
    BANDS = {"95": {"low": 90.0, "high": 110.0}}

    def test_beyond_six_mae_suppresses_even_inside_band(self):
        diagnostics, suppressed = _level_shift(
            100.0, 107.0, 1.0, self.BANDS)
        self.assertTrue(suppressed)
        self.assertEqual(diagnostics["distance"], 7.0)
        self.assertEqual(diagnostics["mae_multiple"], 7.0)
        self.assertIs(diagnostics["last_inside_band_95"], True)

    def test_outside_band_beyond_three_mae_suppresses(self):
        diagnostics, suppressed = _level_shift(
            100.0, 111.0, 3.0, self.BANDS)
        self.assertTrue(suppressed)  # 11 > 3x3, last outside 95%
        self.assertIs(diagnostics["last_inside_band_95"], False)

    def test_inside_band_between_three_and_six_mae_publishes(self):
        _, suppressed = _level_shift(100.0, 104.0, 1.0, self.BANDS)
        self.assertFalse(suppressed)

    def test_no_band_only_six_mae_arm_fires(self):
        diagnostics, suppressed = _level_shift(100.0, 104.0, 1.0, {})
        self.assertFalse(suppressed)
        self.assertIsNone(diagnostics["last_inside_band_95"])
        _, suppressed = _level_shift(100.0, 107.0, 1.0, {})
        self.assertTrue(suppressed)

    def test_plain_language_rule_and_disclaimer(self):
        for text in (DISCLAIMER, SUPPRESSION["rule"]):
            for code in ("B22", "B25", "B26"):
                self.assertNotIn(code, text)
        self.assertIn("level shift", SUPPRESSION["rule"])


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
