import json
import tempfile
import unittest
from pathlib import Path
from liquiditywatch.db import connect
from liquiditywatch.dashboard import load_data,render

def fixture(path):
    with connect(path) as db:
        db.execute("INSERT INTO source(id,url) VALUES('uzonia','https://cbu.uz/')")
        db.execute("INSERT INTO raw_file(source_id,sha256,fetched_at,path) VALUES('uzonia','test1','2026-01-01','fake')")
        db.execute("INSERT INTO raw_file(source_id,sha256,fetched_at,path) VALUES('uzonia','test2','2026-01-02','fake')")
        db.execute("INSERT INTO observation(source_id,period,series,value,raw_id) VALUES('uzonia','2026-01-01','daily:rate','999',1)")
        db.executemany("INSERT INTO observation(source_id,period,series,value,raw_id) VALUES('uzonia',?,'daily:rate',?,2)",[('2026-01-01','13.1'),('2026-01-02','published_empty')])

class DashboardTest(unittest.TestCase):
    def test_latest_snapshot_and_blanks(self):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/"test.sqlite"
            fixture(db)
            data=load_data(db)
            self.assertEqual(data["series"]["uzonia/daily:rate"]["points"],[["2026-01-01",13.1],["2026-01-02",None]])
            out=Path(td)/"preview.html"
            render(db,out)
            s=out.read_text()
            self.assertIn('"2026-01-02",null',s)
            self.assertNotIn('"2026-01-01",999',s)
            self.assertNotIn("/*__LIQUIDITY_DATA__*/null",s)

class StructuralLiquidityTemplateTest(unittest.TestCase):
    def test_sparse_identity_labels_and_csv(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Structural liquidity (derived)",
                     "Tarkibiy likvidlik (hisoblangan)",
                     "Структурная ликвидность (расчётная)",
                     "blank provision is unavailable, not zero",
                     "structural_liquidity_bn_uzs",
                     "derived:structural_liquidity",
                     "L = C − R + A − P",
                     "Reconciliation to official quarterly averages",
                     "Choraklik rasmiy o‘rtacha bilan solishtirish",
                     "Сверка с официальными квартальными средними",
                     "structural-liquidity-reconciliation.csv",
                     "reconciliationTable"):
            self.assertIn(text, html)
        self.assertNotIn("No net surplus is estimated", html)

class AnalyticalHomepageTemplateTest(unittest.TestCase):
    def test_home_hierarchy_labels_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Banking liquidity at a glance",
                     "Bank likvidligi: asosiy ko‘rsatkichlar",
                     "Банковская ликвидность: главное",
                     "Current conditions", "Bugungi holat", "Текущие условия",
                     "Momentum and funding pressure",
                     "Dinamika va moliyalashtirish bosimi",
                     "Динамика и давление финансирования",
                     "Policy stance", "Pul-kredit siyosati holati",
                     "Позиция денежно-кредитной политики",
                     "No forecast published: feasibility audit only",
                     "Prognoz e’lon qilinmaydi: faqat imkoniyat auditi",
                     "Прогноз не публикуется: только аудит возможности",
                     "Data quality and freshness",
                     "Ma’lumotlar sifati va dolzarbligi",
                     "Качество и актуальность данных",
                     "renderHome", "homeText", "home-sec"):
            self.assertIn(text, html)

class HomepageManifestTest(unittest.TestCase):
    def test_homepage_summary_and_tamper_rejection(self):
        from liquiditywatch.release import HOMEPAGE, WATERFALL, validate
        self.assertEqual(len(HOMEPAGE["sections"]), 8)
        self.assertEqual(HOMEPAGE["outlook"],
                         "model_projection_eligible_cells_only")
        self.assertEqual(WATERFALL["unavailable_step"],
                         "breaks_bridge_not_zero")
        with self.assertRaisesRegex(ValueError, "Waterfall manifest"):
            validate({"release": {"waterfall": {"schema": 1,
                                                "layers": []}}})
        with self.assertRaisesRegex(ValueError, "Homepage manifest"):
            validate({"release": {"homepage": {"schema": 1, "sections": [],
                                                "outlook": "forecast"}}})


class ComparisonTemplateTest(unittest.TestCase):
    def test_comparison_labels_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Indicator comparisons",
                     "Ko‘rsatkichlar taqqoslanishi",
                     "Сравнение показателей",
                     "No interpolation and no forward-fill",
                     "dual axes are not used",
                     "not causal, not significance-tested",
                     "comparisonPanel", "comparisonAssocTable",
                     "appendComparisons", "compCompare"):
            self.assertIn(text, html)


class DownloadCentreTemplateTest(unittest.TestCase):
    def test_download_centre_labels_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Download centre", "Yuklab olish markazi",
                     "Центр загрузок", "Full bundle (ZIP)",
                     "Excel workbook", "Codebook (CSV)",
                     "Missing values are blank with a quality flag, never zero",
                     "downloadCentre", "dlBundle", "dlExcel",
                     "observations_${f}.csv", "manifest.json"):
            self.assertIn(text, html)


class AccessibilityTemplateTest(unittest.TestCase):
    def test_b21_accessibility_and_performance_hooks(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("skip-link", 'id="main"', "prefers-reduced-motion",
                     "content-visibility:auto", "min-height:40px",
                     "ArrowRight", "MutationObserver", "bucket"):
            self.assertIn(text, html)


class ForecastFeasibilityTemplateTest(unittest.TestCase):
    def test_feasibility_labels_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Forecast feasibility audit",
                     "Prognoz imkoniyati auditi",
                     "Аудит возможности прогноза",
                     "No future values are shown",
                     "forecastPanel", "forecastFeasibilityTable",
                     "appendForecastFeasibility",
                     "LiquidityWatch-forecast-feasibility.csv"):
            self.assertIn(text, html)


class ForecastBenchmarkTemplateTest(unittest.TestCase):
    def test_benchmark_labels_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Simple comparison models for forecasts (experimental)",
                     "Prognoz uchun oddiy taqqoslash modellari (eksperimental)",
                     "Простые сравнительные модели прогноза (экспериментально)",
                     "no current-origin future values are shown",
                     "benchmarkPanel", "benchmarkTable",
                     "appendForecastBenchmarks",
                     "LiquidityWatch-forecast-benchmarks.csv"):
            self.assertIn(text, html)


class ForecastModelTemplateTest(unittest.TestCase):
    def test_model_labels_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Forecast models (experimental)",
                     "Prognoz modellari (eksperimental)",
                     "Прогнозные модели (экспериментально)",
                     "No current-origin future values are shown",
                     "modelPanel", "modelTable",
                     "appendForecastModels",
                     "LiquidityWatch-forecast-models.csv"):
            self.assertIn(text, html)


class ForecastBacktestTemplateTest(unittest.TestCase):
    def test_backtest_labels_all_languages(self):
        html = (Path(__file__).resolve().parent.parent
                / "dashboard" / "index.html").read_text()
        for text in ("Forecast accuracy backtest (past data)",
                     "Prognoz aniqligi tekshiruvi (o‘tmishdagi ma’lumotlar)",
                     "Проверка точности прогноза (прошлые данные)",
                     "No current-origin future values are shown",
                     "backtestPanel", "backtestTable",
                     "appendForecastBacktest",
                     "LiquidityWatch-forecast-backtest.csv"):
            self.assertIn(text, html)
