import copy
import io
import json
import unittest

from liquiditywatch.cpi import parse_cpi
from liquiditywatch.monthly_tables import parse_bank_survey
from liquiditywatch.programme5 import build_programme5, summary, validate_programme5


def cpi_payload(months=35, last=107.0):
    row = {"Code": "1", "Klassifikator_en": "Cumulative index"}
    year, month = 2024, 1
    for i in range(months):
        row[f"{year}-M{month:02d}"] = last if i == months - 1 else 108.0
        month += 1
        if month > 12:
            year, month = year + 1, 1
    return json.dumps([{"metadata": [], "data": [row]}]).encode()


def bank_payload():
    import openpyxl
    from datetime import date
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["OTHER DEPOSITORY CORPORATIONS (COMMERCIAL BANKS) SURVEY"])
    ws.append([])
    dates = [date(2017 + (i // 12), i % 12 + 1, 1) for i in range(120)]
    ws.append(["Billions of UZS"] + dates)
    claims = [1000.0 * (1.01 ** i) for i in range(120)]
    deposits = [500.0 * (1.02 ** i) for i in range(120)]
    ws.append(["Claims on other sectors (loans and other financial claims)"] + claims)
    ws.append(["Claims on other financial corporations"] + [c * 0.1 for c in claims])
    ws.append(["Claims on state and local government"] + [0.0] * 120)
    ws.append(["Claims on public nonfinancial corporations"] + [c * 0.2 for c in claims])
    ws.append(["Claims on private sector"] + [c * 0.7 for c in claims])
    ws.append(["Transferable deposits included in broad money"] + [d * 0.4 for d in deposits])
    ws.append(["Other deposits included in broad money"] + [d * 0.55 for d in deposits])
    ws.append(["Deposits excluded from broad money"] + [d * 0.05 for d in deposits])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def fixture():
    return {
        "series": {"uzonia/daily:rate": {"points": [["2026-12-24", 13.74]]}},
        "policy": {"intervals": [["2025-03-24", "2027-12-31", 14.0]]},
        "structural_liquidity": {
            "latest_available": {"date": "2026-12-21",
                                 "value_trillion_uzs": 109.719},
            "coverage": {"numeric": 352, "observations": 740}},
        "structural_reconciliation": {"quarters": [
            {"quarter": "2026-Q3", "official_benchmark_trillion_uzs": 87.3,
             "status": "reconciled_provisional"}]},
        "liquidity_decomposition": {"quarters": [
            {"quarter": "2026-Q3", "autonomous_account": {
                "identified_total_trillion_uzs": 10.6,
                "residual_vs_average_change_trillion_uzs": 2.3}}]},
        "bank_survey": parse_bank_survey(bank_payload(), "https://cbu.uz/x.xlsx"),
        "cpi": parse_cpi(cpi_payload(), "https://api.siat.stat.uz/x.json"),
    }


class Programme5Tests(unittest.TestCase):
    def test_corridor_real_bank_and_interpretation(self):
        data = fixture()
        section = build_programme5(data)
        self.assertTrue(validate_programme5(section, data))
        corr = section["corridor"]["latest"]
        self.assertEqual((corr["floor_percent"], corr["ceiling_percent"]), (12.0, 16.0))
        self.assertAlmostEqual(corr["position"], (13.74 - 12) / 4, places=4)
        self.assertEqual(section["real_policy_rate"]["real_policy_rate_pp"], 7.0)
        bank = section["bank_depth"]
        self.assertGreater(bank["claims_to_deposits"], 0)
        self.assertIn("other financial claims", bank["formula"])
        claims = section["interpretation"]["claims"]
        self.assertEqual(len(claims), 5)
        for claim in claims:
            self.assertEqual(set(claim["text"]), {"en", "uz", "ru"})
            self.assertNotIn("caused", claim["text"]["en"].lower())
        self.assertEqual(summary(section)["unavailable"], 2)
        self.assertIsNone(section["composite_score"])

    def test_tamper_rejected_and_unavailable_explicit(self):
        data = fixture()
        section = build_programme5(data)
        bad = copy.deepcopy(section)
        bad["bank_depth"]["claims_to_deposits"] = 9.99
        with self.assertRaises(ValueError):
            validate_programme5(bad, data)
        bare = fixture()
        bare["bank_survey"] = {"status": "unavailable", "rows": []}
        bare["cpi"] = {"status": "unavailable", "rows": []}
        section = build_programme5(bare)
        self.assertEqual(section["bank_depth"]["status"], "unavailable")
        self.assertEqual(section["real_policy_rate"]["status"], "unavailable")
        ids = {u["id"] for u in section["unavailable"]}
        self.assertIn("credit_dollarization", ids)

    def test_parsers_reject_bad_inputs(self):
        with self.assertRaises(ValueError):
            parse_cpi(cpi_payload(last=500.0), "https://api.siat.stat.uz/x")
        payload = bytearray(bank_payload())
        with self.assertRaises(Exception):
            parse_bank_survey(bytes(payload[:200]), "https://cbu.uz/x.xlsx")


if __name__ == "__main__":
    unittest.main()
