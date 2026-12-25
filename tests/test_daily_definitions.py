from decimal import Decimal
import unittest

from liquiditywatch.daily_definitions import (
    DAILY_DEFINITIONS, check_combination, daily_definition,
    expected_daily_ids, identity_inputs, validate_daily_definitions)
from liquiditywatch.diagnostics import daily_definition_audit, surplus_diagnostics


class DailyDefinitionsTest(unittest.TestCase):
    def test_every_daily_series_has_verified_definition(self):
        self.assertTrue(validate_daily_definitions())
        self.assertEqual(set(DAILY_DEFINITIONS), expected_daily_ids())
        self.assertEqual(len(DAILY_DEFINITIONS), 18)

    def test_turnover_is_flow_balances_are_stocks(self):
        for identifier, record in DAILY_DEFINITIONS.items():
            if identifier.startswith(("interbank_deposits/", "interbank_repo/")):
                self.assertEqual(record["stock_flow"], "flow", identifier)
                self.assertEqual(record["measure_type"], "daily_turnover_flow")
            if identifier.startswith("aggregate_liquidity/"):
                self.assertEqual(record["stock_flow"], "stock", identifier)
                self.assertEqual(record["currency"], "UZS")
                self.assertEqual(record["unit"], "billion UZS")

    def test_reserve_deviation_is_not_required_reserves(self):
        record = daily_definition("aggregate_liquidity/daily:reserve_deviation")
        self.assertIn("not total required reserves", record["definition"])
        self.assertEqual(record["structural_identity_role"], "C_minus_R")

    def test_blank_provision_blocks_identity_not_zero(self):
        record = daily_definition("aggregate_liquidity/daily:provision")
        self.assertEqual(record["definition_status"],
                         "verified_blank_semantics_unresolved")
        self.assertEqual(record["identity_input_status"],
                         "under_review_blank_semantics")
        self.assertIn("never", record["blank_semantics"].lower())
        inputs = identity_inputs()
        self.assertEqual(inputs["P"]["status"], "under_review_blank_semantics")
        self.assertEqual(inputs["C"]["status"], "usable")
        self.assertEqual(inputs["A"]["status"], "usable")

    def test_combination_guard_rejects_stock_flow_mixing(self):
        turnover = ["interbank_deposits/daily:overnight",
                    "interbank_repo/daily:overnight"]
        self.assertEqual(check_combination(turnover),
                         ("flow", "UZS", "billion UZS"))
        with self.assertRaises(ValueError):
            check_combination(turnover +
                              ["aggregate_liquidity/daily:absorption"])
        with self.assertRaises(ValueError):
            check_combination(["uzonia/daily:rate",
                               "aggregate_liquidity/daily:correspondent"])
        with self.assertRaises(ValueError):
            check_combination(["historical/monthly:turnover_bn_uzs"])
        with self.assertRaises(ValueError):
            check_combination([])

    def test_definition_audit_counts_blanks_and_suspects(self):
        tables = {
            "interbank_deposits": {
                "2026-01-05": (Decimal(10), None, None, None),
                "2026-01-06": (None, None, None, None)},
            "interbank_repo": {
                "2026-01-05": (Decimal(10), None, None, None),
                "2026-01-06": (Decimal(5), None, None, None)},
            "uzonia": {"2026-01-05": (Decimal("13.5"),) * 6},
            "aggregate_liquidity": {
                "2026-01-05": (Decimal(100), Decimal(5), Decimal(50), None)},
        }
        audit = daily_definition_audit(tables)
        self.assertEqual(audit["blank_policy"], "blank_is_missing_never_zero")
        self.assertEqual(audit["numeric_zero_cells"], 0)
        self.assertEqual(audit["identical_positive_deposit_repo_rows"],
                         ["2026-01-05"])
        self.assertEqual(audit["sources"]["interbank_deposits"]
                         ["all_blank_rows"], ["2026-01-06"])
        self.assertEqual(audit["sources"]["aggregate_liquidity"]
                         ["series"]["provision"]["blank"], 1)

    def test_surplus_proxy_flags_blank_as_zero_assumption(self):
        rows = surplus_diagnostics({
            "2026-04-01": (Decimal(5000), Decimal(1000), Decimal(2000), None)})
        self.assertTrue(rows[0]["blank_provision_treated_as_zero"])
        self.assertEqual(rows[0]["definition_status"],
                         "under_review_blank_semantics")
        self.assertFalse(rows[0]["validated"])


if __name__ == "__main__":
    unittest.main()
