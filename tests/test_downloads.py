import csv
import io
import json
import unittest
import zipfile

from liquiditywatch.downloads import (
    build_bundle, collect_observations, summary, validate_bundle)


def fixture():
    registry = {"indicators": [
        {"id": "uzonia/daily:rate", "kind": "published",
         "names": {"uz": "UZONIA", "en": "UZONIA", "ru": "UZONIA"},
         "source": {"publisher": "Central Bank of Uzbekistan",
                    "url": "https://cbu.uz/uzonia", "adapter": "daily_export"},
         "frequency": "daily", "unit": "percent",
         "measure_type": "overnight_rate", "definition": "Overnight rate.",
         "expected_publication_lag": {"unit": "business_days_since_latest",
                                      "current_max": 1, "awaiting_max": 3,
                                      "basis": "operational_threshold_not_official_deadline"},
         "latest_observation": "2026-12-24",
         "latest_successful_retrieval": "2026-12-25T00:00:00+00:00",
         "coverage": {"first": "2026-12-23", "last": "2026-12-24",
                      "observations": 2, "numeric": 1, "missing": 1},
         "revision_policy": "daily", "validation_status": "validated",
         "freshness": {"status": "current", "age": 1,
                       "age_unit": "business_days_since_latest",
                       "reason": "current"},
         "dependencies": [], "structural_break_ids": []},
        {"id": "policy", "kind": "published",
         "names": {"uz": "Asosiy stavka", "en": "Policy rate",
                   "ru": "Основная ставка"},
         "source": {"publisher": "Central Bank of Uzbekistan",
                    "url": "https://cbu.uz/policy", "adapter": "policy_workbook"},
         "frequency": "interval", "unit": "percent",
         "measure_type": "effective_rate_interval",
         "definition": "Policy rate interval.",
         "expected_publication_lag": {"unit": "days_past_interval_end",
                                      "current_max": 0, "awaiting_max": 10,
                                      "basis": "operational_threshold_not_official_deadline"},
         "latest_observation": "2026-12-31",
         "latest_successful_retrieval": "2026-12-25T00:00:00+00:00",
         "coverage": {"first": "2026-01-01", "last": "2026-12-31",
                      "observations": 1, "numeric": 1, "missing": 0},
         "revision_policy": "policy", "validation_status": "validated",
         "freshness": {"status": "current", "age": 0,
                       "age_unit": "days_past_interval_end",
                       "reason": "current"},
         "dependencies": [], "structural_break_ids": []},
        {"id": "derived:uzonia_policy_spread", "kind": "derived",
         "names": {"uz": "Farq", "en": "Spread", "ru": "Спред"},
         "source": {"publisher": "LiquidityWatch UZ (derived)",
                    "url": None, "adapter": "dashboard_calculation"},
         "frequency": "daily", "unit": "percentage points",
         "measure_type": "derived_daily", "definition": "UZONIA - policy.",
         "expected_publication_lag": {"unit": "business_days_since_latest",
                                      "current_max": 1, "awaiting_max": 3,
                                      "basis": "operational_threshold_not_official_deadline"},
         "latest_observation": "2026-12-23",
         "latest_successful_retrieval": "2026-12-25T00:00:00+00:00",
         "coverage": {"first": "2026-12-23", "last": "2026-12-23",
                      "observations": None, "numeric": None, "missing": None},
         "revision_policy": "derived",
         "validation_status": "validated_descriptive",
         "freshness": {"status": "current", "age": 1,
                       "age_unit": "business_days_since_latest",
                       "reason": "current"},
         "dependencies": ["uzonia/daily:rate", "policy"],
         "structural_break_ids": []},
    ]}
    return {
        "series": {"uzonia/daily:rate": {
            "source": "https://cbu.uz/uzonia",
            "points": [["2026-12-23", 13.74], ["2026-12-24", None]]}},
        "policy": {"intervals": [["2026-01-01", "2026-12-31", 14.0]],
                   "source": "https://cbu.uz/policy", "disputed": []},
        "concentration": [], "quarterly_reviews": [],
        "indicator_registry": registry,
        "release": {"release_id": "lw-0123456789abcdef0123",
                    "generated_at": "2026-12-25T00:00:00+00:00",
                    "previous_release": None,
                    "revision_log": {"baseline": "previous_release",
                                     "values_revised": 1,
                                     "examples": [{
                                         "kind": "revised",
                                         "indicator": "uzonia/daily:rate",
                                         "period": "2026-12-23",
                                         "previous": 13.7, "current": 13.74}]}},
    }


class DownloadsTest(unittest.TestCase):
    def test_tidy_rows_missing_blank_and_source_dedup(self):
        data = fixture()
        files = build_bundle(data)
        daily = list(csv.DictReader(io.StringIO(
            files["observations_daily.csv"].decode())))
        self.assertEqual(len(daily), 3)  # 2 UZONIA + 1 derived spread
        missing = [r for r in daily if r["period"] == "2026-12-24"][0]
        self.assertEqual(missing["value"], "")
        self.assertEqual(missing["quality_flag"], "missing_or_withheld")
        spread = [r for r in daily
                  if r["indicator_id"].startswith("derived:")][0]
        self.assertAlmostEqual(float(spread["value"]), -0.26)
        # Source URL appears once in sources.csv, never per observation row.
        self.assertNotIn("https://", files["observations_daily.csv"].decode())
        sources = list(csv.DictReader(io.StringIO(
            files["sources.csv"].decode())))
        self.assertEqual(len(sources), 2)
        codebook = list(csv.DictReader(io.StringIO(
            files["codebook.csv"].decode())))
        self.assertEqual(len(codebook), 3)
        self.assertTrue(all(r["unit"] and r["definition"]
                            for r in codebook))

    def test_bundle_reproducible_and_validated(self):
        data = fixture()
        first, second = build_bundle(data), build_bundle(data)
        self.assertEqual(first, second)
        self.assertTrue(validate_bundle(first, data))
        manifest = json.loads(first["manifest.json"])
        self.assertEqual(manifest["release_id"],
                         "lw-0123456789abcdef0123")
        self.assertEqual(manifest["observations"], 4)
        self.assertEqual(manifest["missing_values"], 1)
        with zipfile.ZipFile(io.BytesIO(
                first["liquiditywatch-data.zip"])) as archive:
            self.assertIn("codebook.csv", archive.namelist())
            self.assertIn("liquiditywatch-data.xlsx", archive.namelist())
        tampered = dict(first)
        tampered["codebook.csv"] = b"tampered"
        with self.assertRaises(ValueError):
            validate_bundle(tampered, data)

    def test_excel_sheets_and_values(self):
        from openpyxl import load_workbook
        files = build_bundle(fixture())
        workbook = load_workbook(io.BytesIO(
            files["liquiditywatch-data.xlsx"]), read_only=True)
        self.assertEqual(workbook.sheetnames,
                         ["README", "codebook", "daily", "monthly",
                          "quarterly", "interval", "sources", "revisions",
                          "quality"])
        daily = list(workbook["daily"].iter_rows(values_only=True))
        self.assertEqual(daily[0][:3],
                         ("indicator_id", "period", "period_end"))
        self.assertEqual(len(daily), 4)  # header + 3 rows
        revisions = list(workbook["revisions"].iter_rows(values_only=True))
        self.assertEqual(revisions[1][0], "revised")

    def test_summary_counts(self):
        result = summary(fixture())
        self.assertEqual(result["indicators"], 3)
        self.assertEqual(result["observations"], 4)
        self.assertEqual(result["observations_by_frequency"]["daily"], 3)
        self.assertEqual(result["observations_by_frequency"]["interval"], 1)
        rows = collect_observations(fixture())
        self.assertTrue(all(r["quality_flag"] for r in rows))


if __name__ == "__main__":
    unittest.main()
