import copy
from datetime import date, datetime
from io import BytesIO
import unittest

from liquiditywatch import liquidity_review as lr
from liquiditywatch.autonomous_factors import (
    build_autonomous_factors, parse_reserve_page,
    validate_autonomous_factors)

REVIEWS = [
    {"quarter": "2026-Q2", "indicator": "budget_operations_liquidity_contribution",
     "measure_type": "cumulative_quarterly_flow", "unit": "trillion UZS",
     "value": 33.4, "page": 5, "source": "https://cbu.uz/r.pdf#page=5",
     "sha256": "a" * 64},
    {"quarter": "2026-Q2", "indicator": "gold_purchases",
     "measure_type": "cumulative_quarterly_flow", "unit": "trillion UZS",
     "value": 38.2, "page": 8, "source": "https://cbu.uz/r.pdf#page=8",
     "sha256": "a" * 64},
    {"quarter": "2026-Q2", "indicator": "fx_net_interventions_volume",
     "measure_type": "cumulative_quarterly_volume", "unit": "trillion UZS",
     "value": 41.8, "page": 8, "source": "https://cbu.uz/r.pdf#page=8",
     "sha256": "a" * 64},
]


def workbook_payload():
    from openpyxl import Workbook
    wb = Workbook()
    sheet = wb.active
    sheet.title = "2.1"
    sheet.append(["Central bank survey"])
    sheet.append(["billions of UZS"])
    sheet.append(["Indicators", "01.01.26", "01.02.26"])
    rows = {
        "Net foreign assets": [700000, 710000],
        "Monetary gold": [600000, 610000],
        "Claims on central government": [None, 0],
        "Liabilities to central government": [-120000, -121000],
        "Net claims on central government": [-120000, -121000],
        "Currency in circulation": [80000, 81000],
        "Liabilities to other depository corporations": [25000, 26000],
        "Liabilities to other sectors": [1000, 1000],
        "Monetary base": [106000, 108000],
        "Other liabilities to other depository corporations": [70000, 72000],
    }
    for label, values in rows.items():
        sheet.append([label] + values)
    sheet = wb.create_sheet("3.3")
    sheet.append(["Balance of the required reserves"])
    sheet.append(["billions of UZS"])
    sheet.append([datetime(2026, 1, 1), 19000, None, 19000])
    sheet.append([datetime(2026, 2, 1), 19500, 500, 19000])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


RESERVE_PAGE = b"""<html><body>Reserve Requirement Ratios
(from July 1, 2026) Deposits in national currency 4 percent
Deposits in foreign currency 7 percent Averaging ratio 1,0
</body></html>"""


class AutonomousFactorsTest(unittest.TestCase):
    def build(self, **kwargs):
        return build_autonomous_factors(
            REVIEWS, workbook_payload(), "https://cbu.uz/wb.xlsx",
            RESERVE_PAGE, today=date(2026, 12, 25), **kwargs)

    def test_classes_signs_and_coverage(self):
        result = self.build()
        self.assertTrue(validate_autonomous_factors(result, REVIEWS))
        by_id = {f["id"]: f for f in result["factors"]}
        self.assertEqual(result["summary"]["factors"], 29)
        self.assertEqual(result["summary"]["by_class"]["unavailable"], 8)
        budget = next(o for o in result["observations"]
                      if o["factor"] == "budget_operations_contribution")
        self.assertEqual(budget["signed_liquidity_contribution"], 33.4)
        for fid in ("gold_purchases", "fx_net_interventions_volume",
                    "currency_in_circulation_stock",
                    "monetary_gold_valuation_stock",
                    "other_liabilities_to_banks_proxy"):
            obs = [o for o in result["observations"] if o["factor"] == fid]
            self.assertTrue(obs, fid)
            self.assertTrue(all(
                o["signed_liquidity_contribution"] is None for o in obs), fid)
        self.assertEqual(by_id["other_liabilities_to_banks_proxy"]["class"],
                         "proxy_stock")
        self.assertEqual(by_id["government_spending_gross"]["status"],
                         "unavailable")
        self.assertEqual(
            by_id["central_government_liabilities_at_cbu"]["latest"]["value"],
            121.0)
        self.assertEqual(result["audit"]["workbook"]["status"], "validated")
        self.assertEqual(
            result["audit"]["reserve_requirements"]["status"], "validated")

    def test_tamper_and_stock_signed_contribution_rejected(self):
        result = self.build()
        tampered = copy.deepcopy(result)
        stock = next(o for o in tampered["observations"]
                     if o["factor"] == "currency_in_circulation_stock")
        stock["signed_liquidity_contribution"] = -1.0
        with self.assertRaises(ValueError):
            validate_autonomous_factors(tampered, REVIEWS)
        tampered = copy.deepcopy(result)
        tampered["observations"] = [
            o for o in tampered["observations"]
            if o["factor"] != "gold_purchases"]
        with self.assertRaises(ValueError):
            validate_autonomous_factors(tampered, REVIEWS)
        previous = copy.deepcopy(result)
        previous["observations"].append(
            {**previous["observations"][0], "period": "2019-Q4"})
        with self.assertRaises(ValueError):
            validate_autonomous_factors(result, REVIEWS, previous=previous)

    def test_workbook_failure_preserves_baseline_monthly(self):
        baseline = self.build()
        result = build_autonomous_factors(
            REVIEWS, b"not a workbook", "https://cbu.uz/wb.xlsx",
            RESERVE_PAGE, baseline=baseline, today=date(2026, 12, 25))
        self.assertEqual(result["audit"]["workbook"]["status"],
                         "preserved_baseline")
        self.assertTrue(validate_autonomous_factors(
            result, REVIEWS, previous=baseline))

    def test_reserve_page_mismatch_under_review(self):
        page = RESERVE_PAGE.replace(b"7 percent", b"6 percent")
        result = build_autonomous_factors(
            REVIEWS, workbook_payload(), "https://cbu.uz/wb.xlsx", page,
            today=date(2026, 12, 25))
        by_id = {f["id"]: f for f in result["factors"]}
        self.assertEqual(by_id["reserve_ratio_foreign_currency"]["status"],
                         "under_review")
        self.assertTrue(validate_autonomous_factors(result, REVIEWS))
        parsed = parse_reserve_page(RESERVE_PAGE)
        self.assertEqual(parsed["effective_from"], "2026-07-01")
        self.assertEqual(parsed["averaging_ratio"], 1.0)

    def test_review_extraction_issuance_outstanding_deposits(self):
        body = (
            "The Ministry of Economy and Finance issued a total of 9.4 "
            "trln soums of government securities during the period. "
            "As of 1 July 2026, the outstanding stock of the Ministry "
            "of Economy and Finance's bonds stood at 55.2 trln soums. "
            "In Q2, the volume of term deposits placed with commercial "
            "banks through auctions increased by 84 percent from Q1 "
            "to 14.8 trln soums.")
        result = lr.extract_review(
            ["Money Market and Liquidity Review 2026 Q2", body,
             "x", "x", "x"], "2026-Q2")
        values = {o["indicator"]: o["value"]
                  for o in result["observations"]}
        self.assertEqual(values["government_securities_issuance"], "9.4")
        self.assertEqual(values["government_securities_outstanding"], "55.2")
        self.assertEqual(
            values["budget_organization_term_deposits_placed"], "14.8")


if __name__ == "__main__":
    unittest.main()
