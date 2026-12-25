import copy
import json
import unittest
from pathlib import Path

from liquiditywatch.scenario_simulator import (
    build_simulator, simulate, validate_simulator)

SNAPSHOT = Path("/tmp/lw-b26-snapshot.json")
BASELINE = {
    "date": "2026-12-21", "C_tn": 22.618, "R_tn": 22.324,
    "A_tn": 109.536, "P_tn": 0.111, "L_tn": 109.719,
    "policy_rate_percent": 14.0,
    "reserve_ratio_nc_percent": 4.0,
    "reserve_ratio_fx_percent": 7.0, "averaging_ratio": 1.0,
    "uzonia_percent": 13.7419, "uzonia_date": "2026-12-24",
    "reserve_base": "unavailable_user_assumption_required",
}


class SimulateTest(unittest.TestCase):
    def test_autonomous_shocks_move_l_one_for_one(self):
        result = simulate(BASELINE, {"fiscal_tsa_tn": 10.0})
        self.assertEqual(result["delta_L_tn"], 10.0)
        result = simulate(BASELINE, {"cash_change_tn": 5.0})
        self.assertEqual(result["delta_L_tn"], -5.0)
        result = simulate(BASELINE, {"fx_gold_tn": -3.0})
        self.assertEqual(result["delta_L_tn"], -3.0)

    def test_reshuffle_leaves_l_unchanged(self):
        for inputs in ({"absorption_change_tn": 10.0},
                       {"provision_change_tn": 10.0}):
            result = simulate(BASELINE, inputs)
            self.assertEqual(result["delta_L_tn"], 0.0)
            self.assertEqual(result["components_tn"]["L"], 109.719)

    def test_reserve_base_assumption_required(self):
        result = simulate(BASELINE,
                          {"reserve_ratio_nc_percent": 5.0})
        self.assertEqual(result["status"],
                         "partial_reserve_base_missing")
        self.assertEqual(result["delta_R_tn"], 0.0)
        result = simulate(BASELINE, {
            "reserve_ratio_nc_percent": 5.0,
            "assumed_base_nc_tn": 400.0})
        self.assertEqual(result["delta_R_tn"], 4.0)
        self.assertEqual(result["delta_L_tn"], -4.0)

    def test_policy_passthrough_is_assumption(self):
        result = simulate(BASELINE, {
            "policy_rate_percent": 15.0, "passthrough": 0.8})
        self.assertAlmostEqual(
            result["uzonia_scenario_percent"], 14.5419)
        self.assertEqual(result["delta_L_tn"], 0.0)

    def test_bounds_and_infeasible_flags(self):
        result = simulate(BASELINE, {"fiscal_tsa_tn": 999})
        self.assertEqual(result["status"], "invalid_inputs")
        result = simulate(BASELINE,
                          {"absorption_change_tn": -200.0})
        self.assertIn("negative_absorption_infeasible",
                      result["flags"])


@unittest.skipUnless(SNAPSHOT.exists(), "genuine snapshot absent")
class GenuineSimulatorTest(unittest.TestCase):
    def test_build_and_tamper(self):
        data = json.loads(SNAPSHOT.read_text())
        simulator = build_simulator(data)
        self.assertEqual(simulator["baseline"]["date"],
                         "2026-12-21")
        self.assertEqual(simulator["summary"]["baseline_L_tn"],
                         109.719)
        self.assertEqual(len(simulator["presets"]), 8)
        self.assertTrue(validate_simulator(simulator, data))
        tampered = copy.deepcopy(simulator)
        tampered["baseline"]["L_tn"] += 1
        with self.assertRaises(ValueError):
            validate_simulator(tampered, data)


class TemplateTest(unittest.TestCase):
    def test_panel_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("simulatorPanel", "simulatorTable",
                     "simulatorCsv", "simulatorPng",
                     "simulatorPreset", "simulatorChart",
                     "Scenario simulator (accounting)",
                     "Stsenariy simulyatori",
                     "Симулятор сценариев",
                     "appendScenarioSimulator"):
            self.assertIn(text, html)


if __name__ == "__main__":
    unittest.main()
