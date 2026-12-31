import copy
import unittest
from datetime import date, timedelta

from liquiditywatch.commentary import (
    build_commentary, summary, validate_commentary)


def snapshot():
    start = date(2026, 11, 1)
    days = [(start + timedelta(days=i)).isoformat() for i in range(40)]
    series = {
        "uzonia/daily:rate": {"source": "https://cbu.uz/uzonia",
                              "points": [[d, 13.0 + i / 100]
                                         for i, d in enumerate(days)]},
    }
    for key, base in (("correspondent", 20000), ("reserve_deviation", 1000),
                      ("absorption", 50000)):
        series[f"aggregate_liquidity/daily:{key}"] = {
            "source": "https://cbu.uz/aggregate",
            "points": [[d, base + i * 10] for i, d in enumerate(days)]}
    series["aggregate_liquidity/daily:provision"] = {
        "source": "https://cbu.uz/aggregate",
        "points": [[d, None] for d in days]}
    quarter = lambda q, level, excess, net: {
        "quarter": q,
        "levels_trillion_uzs": {"L": level, "excess_C_minus_R": excess,
                                "net_A_minus_P": net, "C": 20.0, "R": 19.0},
        "official_source": "https://cbu.uz/review.pdf#page=4",
        "change": {"previous_quarter": "2026-Q2", "dL_trillion_uzs": 12.9,
                   "d_excess_C_minus_R_trillion_uzs": -0.8,
                   "d_net_A_minus_P_trillion_uzs": 13.4,
                   "identity_residual_trillion_uzs": 0.3,
                   "status": "official_inconsistency_unresolved"},
        "autonomous_account": {
            "contributions": [{"factor": "budget_operations_contribution",
                               "value_trillion_uzs": 10.8,
                               "source": "https://cbu.uz/review.pdf#page=5"}],
            "identified_total_trillion_uzs": 10.6,
            "residual_vs_average_change_trillion_uzs": 2.3,
            "completeness": {"named_signed_factors_present": 2,
                             "named_signed_factors_expected": 3,
                             "status": "partial_signed_coverage"}},
    }
    registry_ids = [
        "uzonia/daily:rate", "policy", "derived:uzonia_policy_spread",
        "aggregate_liquidity/daily:correspondent",
        "aggregate_liquidity/daily:reserve_deviation",
        "aggregate_liquidity/daily:absorption",
        "aggregate_liquidity/daily:provision",
        "derived:structural_liquidity",
        "derived:liquidity_change_decomposition",
        "review:structural_liquidity:quarterly_average_stock",
        "review:net_monetary_policy_position:quarterly_average_stock",
        "review:concentration_borrow_top3:quarterly_average_share",
        "review:concentration_lend_top3:quarterly_average_share",
    ]
    return {
        "series": series,
        "policy": {"intervals": [["2026-01-01", "2026-12-31", 14.0]],
                   "source": "https://cbu.uz/policy.xlsx"},
        "concentration": [
            {"quarter": "2026-Q2", "borrow_top3": 74.0, "lend_top3": 51.0,
             "source": "https://cbu.uz/q2.pdf#page=13"},
            {"quarter": "2026-Q3", "borrow_top3": 66.0, "lend_top3": 46.0,
             "source": "https://cbu.uz/q3.pdf#page=3"}],
        "quarterly_reviews": [],
        "structural_liquidity": {
            "method_source": "https://cbu.uz/review.pdf#page=4",
            "latest_available": {"date": days[-4],
                                 "value_trillion_uzs": 109.719},
            "coverage": {"first": days[0], "last": days[-1],
                         "observations": 40, "numeric": 36, "missing": 4,
                         "missing_reasons": {"p_missing": 4}}},
        "structural_reconciliation": {"quarters": [{
            "quarter": "2026-Q3", "official_benchmark_trillion_uzs": 87.3,
            "official_source": "https://cbu.uz/review.pdf#page=4",
            "status": "reconciled_provisional",
            "methods": {"calendar_carry_forward_conditional":
                        {"difference_trillion_uzs": -0.035}}}]},
        "autonomous_factors": {"summary": {"by_status": {"unavailable": 8}}},
        "liquidity_decomposition": {"quarters": [
            quarter("2026-Q2", 74.4, 1.8, 72.6),
            quarter("2026-Q3", 87.3, 1.0, 86.0)]},
        "structural_breaks": {"breaks": [{
            "id": "absorption_repo_2026", "status": "realised",
            "effective_date": "2026-07-16", "date_precision": "day",
            "title": {"uz": "REPO auksionlari", "en": "REPO auctions",
                      "ru": "Аукционы РЕПО"},
            "affected_indicators": ["derived:structural_liquidity"],
            "source": {"url": "https://cbu.uz/news/"}}]},
        "indicator_registry": {
            "summary": {"indicators": 87, "by_status": {
                "current": 54, "awaiting_publication": 23,
                "under_review": 2, "source_unavailable": 8}},
            "indicators": [{"id": i} for i in registry_ids]},
    }


class CommentaryTest(unittest.TestCase):
    def test_builds_all_claim_types_and_languages(self):
        data = snapshot()
        payload = build_commentary(data)
        self.assertEqual(payload["summary"]["items"], 13)
        self.assertEqual(payload["summary"]["by_claim_type"], {
            "accounting": 4, "association": 1, "interpretation": 1,
            "observed": 6, "unavailable": 1})
        for item in payload["items"]:
            for lang in ("uz", "en", "ru"):
                self.assertTrue(item["text"][lang].strip(), item["id"])
        self.assertTrue(validate_commentary(payload, data))
        self.assertEqual(summary(payload)["commentary_hash"],
                         payload["commentary_hash"])

    def test_deterministic_and_localised_numbers(self):
        data = snapshot()
        first, second = build_commentary(data), build_commentary(data)
        self.assertEqual(first, second)
        rates = next(i for i in first["items"] if i["id"] == "current_rates")
        self.assertIn(",", rates["text"]["uz"].split("%")[0][-5:])
        self.assertIn(".", rates["text"]["en"].split("%")[0][-5:])
        self.assertIn("2026", rates["text"]["ru"])

    def test_tampered_value_or_text_rejected(self):
        data = snapshot()
        payload = build_commentary(data)
        tampered = copy.deepcopy(payload)
        tampered["items"][0]["values"]["uzonia_percent"] += 1
        with self.assertRaises(ValueError):
            validate_commentary(tampered, data)
        tampered = copy.deepcopy(payload)
        tampered["items"][0]["text"]["en"] = "UZONIA was 99%."
        with self.assertRaises(ValueError):
            validate_commentary(tampered, data)

    def test_causal_association_and_forecast_rejected(self):
        data = snapshot()
        payload = build_commentary(data)
        causal = copy.deepcopy(payload)
        item = next(i for i in causal["items"]
                    if i["claim_type"] == "association")
        item["text"]["en"] += " Absorption caused the move."
        with self.assertRaisesRegex(ValueError, "Causal"):
            validate_commentary(causal, data)
        forecast = copy.deepcopy(payload)
        forecast["items"][0]["text"]["en"] += " Our forecast is higher."
        with self.assertRaisesRegex(ValueError, "Forecast"):
            validate_commentary(forecast, data)

    def test_missing_translation_stale_and_unknown_indicator(self):
        data = snapshot()
        payload = build_commentary(data)
        missing = copy.deepcopy(payload)
        missing["items"][0]["text"]["ru"] = ""
        with self.assertRaisesRegex(ValueError, "Missing ru"):
            validate_commentary(missing, data)
        stale = copy.deepcopy(payload)
        stale["items"][0]["period"]["end"] = "2026-01-01"
        with self.assertRaisesRegex(ValueError, "Stale"):
            validate_commentary(stale, data)
        unknown = copy.deepcopy(payload)
        unknown["items"][0]["indicator_ids"] = ["nope"]
        with self.assertRaisesRegex(ValueError, "unknown indicator"):
            validate_commentary(unknown, data)

    def test_uzonia_move_claim_only_for_sharp_recent_change(self):
        quiet = build_commentary(snapshot())
        self.assertNotIn("uzonia_move", {i["id"] for i in quiet["items"]})
        data = snapshot()
        points = data["series"]["uzonia/daily:rate"]["points"]
        for point in points[-3:]:
            point[1] -= 1.0
        payload = build_commentary(data)
        item = next(i for i in payload["items"] if i["id"] == "uzonia_move")
        self.assertEqual(item["period"]["end"], points[-3][0])
        self.assertAlmostEqual(item["values"]["change_pp"], -0.99)
        self.assertIn("percentage points", item["text"]["en"])
        self.assertTrue(validate_commentary(payload, data))
        self.assertTrue(validate_commentary(quiet, snapshot(), previous=payload))

    def test_structural_text_does_not_contradict_itself(self):
        data = snapshot()
        coverage = data["structural_liquidity"]["coverage"]
        latest = data["structural_liquidity"]["latest_available"]
        coverage["last"] = latest["date"]
        payload = build_commentary(data)
        item = next(i for i in payload["items"] if i["id"] == "structural_latest")
        self.assertNotIn("is unavailable", item["text"]["en"])
        self.assertTrue(validate_commentary(payload, data))

    def test_no_large_move_claim_on_quiet_day(self):
        payload = build_commentary(snapshot())
        self.assertNotIn("large_move",
                         {i["id"] for i in payload["items"]})

    def test_large_move_offset_claim(self):
        data = snapshot()
        corr = data["series"][
            "aggregate_liquidity/daily:correspondent"]["points"]
        absorption = data["series"][
            "aggregate_liquidity/daily:absorption"]["points"]
        corr[-1][1] = corr[-2][1] + 22432
        absorption[-1][1] = absorption[-2][1] - 20668
        payload = build_commentary(data)
        item = next(i for i in payload["items"]
                    if i["id"] == "large_move")
        self.assertEqual(item["claim_type"], "observed")
        self.assertEqual(item["template_key"], "large_move_offset")
        values = item["values"]
        self.assertEqual(values["correspondent_change_bn_uzs"], 22432)
        self.assertEqual(values["absorption_change_bn_uzs"], -20668)
        self.assertEqual(values["net_change_bn_uzs"], 1764)
        self.assertEqual(
            values["correspondent_change_bn_uzs"]
            + values["absorption_change_bn_uzs"],
            values["net_change_bn_uzs"])
        self.assertEqual(values["threshold_bn_uzs"], 5000)
        self.assertIs(values["opposite_signs"], True)
        self.assertIn("5 trln", item["text"]["uz"])
        self.assertIn("ko‘chish", item["text"]["uz"])
        self.assertIn("yangi likvidlik", item["text"]["uz"])
        self.assertIn("reshuffle", item["text"]["en"])
        self.assertIn("not new liquidity", item["text"]["en"])
        self.assertIn("перераспределение", item["text"]["ru"])
        self.assertTrue(validate_commentary(payload, data))
        # The conditional claim disappearing on the next quiet day
        # is not a coverage regression.
        quiet = build_commentary(snapshot())
        self.assertTrue(validate_commentary(
            quiet, snapshot(), previous=payload))

    def test_large_move_same_direction_at_threshold(self):
        data = snapshot()
        corr = data["series"][
            "aggregate_liquidity/daily:correspondent"]["points"]
        absorption = data["series"][
            "aggregate_liquidity/daily:absorption"]["points"]
        corr[-1][1] = corr[-2][1] + 5000
        absorption[-1][1] = absorption[-2][1] + 6000
        payload = build_commentary(data)
        item = next(i for i in payload["items"]
                    if i["id"] == "large_move")
        self.assertEqual(item["template_key"], "large_move")
        self.assertEqual(item["values"]["net_change_bn_uzs"], 11000)
        self.assertIs(item["values"]["opposite_signs"], False)
        self.assertNotIn("reshuffle", item["text"]["en"])
        self.assertTrue(validate_commentary(payload, data))

    def test_unavailable_never_zero_and_residuals_published(self):
        payload = build_commentary(snapshot())
        balances = next(i for i in payload["items"]
                        if i["id"] == "current_balances")
        self.assertIsNone(balances["values"]["provision_trillion_uzs"])
        self.assertIn("unavailable", balances["text"]["en"])
        account = next(i for i in payload["items"]
                       if i["id"] == "autonomous_account")
        self.assertEqual(account["residual"], 2.3)
        self.assertEqual(account["completeness"]["named_signed_factors_present"], 2)


if __name__ == "__main__":
    unittest.main()
