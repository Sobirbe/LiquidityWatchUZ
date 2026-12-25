"""B19: centralised multilingual dictionary and script conversion."""
import re
import unittest
from pathlib import Path

from liquiditywatch import comparisons
from liquiditywatch.autonomous_factors import FACTORS
from liquiditywatch.i18n import (
    DERIVED_NAMES, MEASURE_LABELS, NATIVE_REVIEW_PENDING, REASONS_I18N,
    REVIEW_NAMES, UNAVAILABLE, audit_names, review_name, uz_script,
)
from liquiditywatch.indicator_registry import NAMES
from liquiditywatch.liquidity_review import INDICATORS

DASHBOARD = Path(__file__).resolve().parents[1] / "dashboard" / "index.html"


class CentralDictionaryTest(unittest.TestCase):
    def test_review_and_derived_names_complete(self):
        self.assertEqual(set(REVIEW_NAMES), set(INDICATORS))
        self.assertEqual(audit_names(REVIEW_NAMES), [])
        self.assertEqual(audit_names(DERIVED_NAMES), [])
        self.assertEqual(audit_names(NAMES), [])
        self.assertEqual(
            audit_names({row[0]: row[1] for row in FACTORS}), [])
        measures = {measure for _, measure in INDICATORS.values()}
        self.assertLessEqual(measures, set(MEASURE_LABELS))
        for labels in MEASURE_LABELS.values():
            self.assertTrue(all(labels))

    def test_unavailable_reasons_trilingual(self):
        for identifier, names, _frequency, reason_en in UNAVAILABLE:
            self.assertTrue(all(names), identifier)
            self.assertTrue(reason_en, identifier)
            uz, ru = REASONS_I18N[identifier]
            self.assertTrue(uz and ru, identifier)

    def test_comparisons_reexport_central_dictionary(self):
        self.assertIs(comparisons.REVIEW_NAMES, REVIEW_NAMES)
        self.assertIs(comparisons.DERIVED_NAMES, DERIVED_NAMES)
        self.assertIs(comparisons.UNAVAILABLE, UNAVAILABLE)

    def test_review_name_appends_measure_label(self):
        uz, en, ru = review_name("structural_liquidity",
                                 "quarterly_average_stock")
        self.assertIn("choraklik", uz)
        self.assertIn("quarterly average stock", en)
        self.assertIn("среднеквартальный", ru)
        self.assertIsNone(review_name("no_such_indicator"))

    def test_native_review_pending_flagged(self):
        for identifier in NATIVE_REVIEW_PENDING:
            self.assertTrue(
                identifier in REVIEW_NAMES or identifier in DERIVED_NAMES,
                identifier)


class UzScriptTest(unittest.TestCase):
    def test_latest_latin_orthography(self):
        self.assertEqual(uz_script("O‘zbekiston g‘azna chorak sharh",
                                   "uz-Latn"),
                         "Özbekiston ğazna çorak şarh")
        self.assertEqual(uz_script("SHARH", "uz-Latn"), "ŞARH")
        self.assertEqual(uz_script("AQSH", "uz-Latn"), "AQŞ")

    def test_cyrillic_no_mixed_script(self):
        self.assertEqual(uz_script("MBdagi MB", "uz-Cyrl"), "МБдаги МБ")
        self.assertEqual(uz_script("L = C − R + A − P", "uz-Cyrl"),
                         "L = C − R + A − P")
        self.assertEqual(uz_script("cbu.uz ma’lumotlari", "uz-Cyrl"),
                         "cbu.uz маълумотлари")
        self.assertEqual(uz_script("HHI UZS UZONIA", "uz-Cyrl"),
                         "HHI UZS UZONIA")
        self.assertEqual(uz_script("O‘rtacha choraklik", "uz-Cyrl"),
                         "Ўртача чораклик")

    def test_nested_structures(self):
        self.assertEqual(
            uz_script({"a": ["chorak", "sharh"]}, "uz-Latn"),
            {"a": ["çorak", "şarh"]})


class DashboardI18nTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = DASHBOARD.read_text(encoding="utf-8")

    def test_central_i18n_registry(self):
        match = re.search(r"const I18N=\{([^}]+)\};", self.html)
        self.assertIsNotNone(match)
        registered = [name.strip() for name in match.group(1).split(",")]
        self.assertGreaterEqual(len(registered), 16)
        for name in registered:
            self.assertIn(f"const {name}=", self.html, name)
        self.assertIn("Object.values(I18N)", self.html)

    def test_no_old_latin_fallbacks(self):
        self.assertNotIn("||statusWords.uz", self.html)
        self.assertNotIn("||statusNames.uz", self.html)
        self.assertNotIn("(stock)", self.html.split("stockFlow:")[1][:200])

    def test_catalogue_labels_and_search_localised(self):
        self.assertIn("registryNames[key]", self.html)
        self.assertNotIn(
            'label:r0.indicator.replaceAll("_"," ")+" · "'
            '+r0.measure_type.replaceAll("_"," ")', self.html)
        self.assertIn("function unitLabel(unit)", self.html)
        for text in ("Ko‘rsatkichni qidirish", "Search indicators",
                     "Поиск показателя"):
            self.assertIn(text, self.html)
        self.assertIn('search.id="catalogSearch"', self.html)


if __name__ == "__main__":
    unittest.main()
