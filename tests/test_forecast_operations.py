import copy
import json
import unittest
from pathlib import Path

from liquiditywatch.forecast_operations import (
    build_operations, validate_operations, vintage_of)
from liquiditywatch.indicator_registry import load_research_input

SNAPSHOT = Path("/tmp/lw-b27-snapshot.json")


@unittest.skipUnless(SNAPSHOT.exists(), "genuine snapshot absent")
class OperationsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(SNAPSHOT.read_text())
        cls.research = load_research_input()
        cls.publication = cls.data["forecast_publication"]

    def test_first_vintage_no_matured(self):
        ops = build_operations(self.data, self.research,
                               self.publication)
        self.assertEqual(ops["summary"]["state"], "published")
        self.assertEqual(ops["summary"]["vintages"], 1)
        self.assertEqual(ops["summary"]["matured_cells"], 0)
        self.assertTrue(validate_operations(
            ops, self.data, self.research, self.publication))

    def test_append_only_and_superseded(self):
        first = build_operations(self.data, self.research,
                                 self.publication)
        second = build_operations(self.data, self.research,
                                  self.publication, first)
        # Same vintage: idempotent, no duplicate.
        self.assertEqual(second["summary"]["vintages"], 1)
        older = copy.deepcopy(first)
        older["vintages"][0]["vintage_id"] = "fc-older"
        third = build_operations(self.data, self.research,
                                 self.publication, older)
        self.assertEqual(third["summary"]["vintages"], 2)
        self.assertEqual(third["vintages"][0]["status"],
                         "superseded")
        self.assertEqual(third["vintages"][-1]["status"],
                         "current")

    def test_degradation_simulation(self):
        previous = {"vintages": []}
        for i in range(12):
            vintage = vintage_of(self.publication)
            vintage["vintage_id"] = f"fc-old{i}"
            vintage["status"] = "superseded"
            for cell in vintage["cells"]:
                cell["origin"] = "2026-11-02"
                if cell["id"] == "uzonia/daily:rate":
                    cell["central"] += 5
                    cell["bands"] = {
                        k: [lo + 5, hi + 5]
                        for k, (lo, hi) in cell["bands"].items()}
            previous["vintages"].append(vintage)
        ops = build_operations(self.data, self.research,
                               self.publication, previous)
        self.assertEqual(ops["summary"]["state"],
                         "degraded_cells_present")
        self.assertEqual(ops["summary"]["degraded_cells"], 2)
        self.assertGreater(ops["summary"]["matured_cells"], 0)
        self.assertTrue(validate_operations(
            ops, self.data, self.research, self.publication,
            previous))

    def test_tamper_rejected(self):
        ops = build_operations(self.data, self.research,
                               self.publication)
        tampered = copy.deepcopy(ops)
        tampered["summary"]["vintages"] = 99
        with self.assertRaises(ValueError):
            validate_operations(tampered, self.data, self.research,
                                self.publication)


class TemplateTest(unittest.TestCase):
    def test_panel_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("operationsPanel", "operationsCsv",
                     "Forecast operations and monitoring",
                     "Prognoz operatsiyalari",
                     "Операции и мониторинг прогноза",
                     "appendForecastOperations"):
            self.assertIn(text, html)


if __name__ == "__main__":
    unittest.main()
